"""Kill a process together with its descendants (Linux /proc).

`ros2 launch` answers SIGTERM by stopping its nodes over up to ~10 s. When the GUI
force-kills only the launch process earlier, its nodes are re-parented to init and keep
running (two /slam_toolbox fighting over /map and map->odom). Kill the children too.
"""
import os
import signal


def descendants(pid, proc="/proc"):
    children = {}
    for entry in os.listdir(proc):
        if not entry.isdigit():
            continue
        try:
            with open(f"{proc}/{entry}/stat") as f:
                ppid = int(f.read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        children.setdefault(ppid, []).append(int(entry))
    found, stack = [], [pid]
    while stack:
        for child in children.get(stack.pop(), []):
            found.append(child)
            stack.append(child)
    return found


def kill_tree(pid, sig=signal.SIGKILL, kill=os.kill, proc="/proc"):
    """Signal every descendant first (deepest last found), then pid itself."""
    if not pid:
        return
    for child in reversed(descendants(pid, proc)):
        try:
            kill(child, sig)
        except ProcessLookupError:
            pass
    try:
        kill(pid, sig)
    except ProcessLookupError:
        pass


def kill_pids(pids, sig=signal.SIGKILL, kill=os.kill):
    """Signal pids captured earlier (e.g. by descendants() before a terminate).

    Once the launcher has exited its nodes are re-parented to init, so a later
    descendants()/kill_tree() of the launcher pid no longer finds them.
    """
    for pid in pids:
        try:
            kill(pid, sig)
        except ProcessLookupError:
            pass


def stop_tree(process, grace_ms=3000):
    """Stop a QProcess-run launcher and every node it started; leave no orphans."""
    pid = process.processId()
    tree = descendants(pid) if pid else []
    process.terminate()
    if not process.waitForFinished(grace_ms):
        kill_tree(pid)
        process.waitForFinished(1000)
    # Nodes still alive after the launcher is gone (closing the dashboard on 2026-12-07
    # left async_slam_toolbox running and holding the session lock).
    kill_pids(tree)


def start_time(pid, proc="/proc"):
    """Kernel start time of pid (field 22 of stat), or None if it is gone."""
    try:
        with open(f"{proc}/{pid}/stat") as f:
            return int(f.read().rsplit(")", 1)[1].split()[19])
    except (OSError, ValueError, IndexError):
        return None


def snapshot(pid, proc="/proc"):
    """(pid, start_time) of every descendant, so a later reap cannot hit a reused pid."""
    if not pid:
        return []
    return [(child, start) for child in descendants(pid, proc)
            if (start := start_time(child, proc)) is not None]


def reap(snap, sig=signal.SIGKILL, kill=os.kill, proc="/proc"):
    """Kill nodes from snapshot() that are still the same processes; return how many."""
    killed = 0
    for pid, start in snap:
        if start_time(pid, proc) != start:
            continue
        try:
            kill(pid, sig)
            killed += 1
        except ProcessLookupError:
            pass
    return killed


def terminate_tree(process, reap_after_ms=5000):
    """Non-blocking stop for a QProcess-run `ros2 launch`: terminate, then reap leftovers.

    2026-12-08: terminate() alone let `ros2 launch` exit while slam_toolbox, map_server
    and six lifecycle_managers stayed alive under init, so a fresh SLAM/AMCL fought old
    nodes over /map and map->odom and Nav2 never got a usable pose.
    """
    from PyQt6.QtCore import QTimer
    snap = snapshot(process.processId())
    process.terminate()
    QTimer.singleShot(reap_after_ms, lambda: reap(snap))
