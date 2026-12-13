import json
import math

# AMCL for this robot. PROVISIONAL: derived from bench observations, to be re-tuned with
# localisation logs (and UMBmark) once motion is approved.
#  * Camsense X2 usable range ~0.12-8 m (driver reports range_max 10 m; far returns are sparse).
#  * Odometry: 1 m push within ~4-6 mm (CPR calibrated) -> low translation noise (alpha3);
#    hand turns under-reported by ~7.5 % (track/slip) -> higher rotation noise (alpha1).
#  * Slow robot (<= 0.20 m/s): update every 10 cm / ~6 deg instead of 25 cm / 11 deg.
#  * recovery_alpha_* > 0 lets AMCL inject random particles when the scan stops matching.
AMCL_DEFAULTS = dict(
    laser_min_range=0.12, laser_max_range=8.0, max_beams=60,
    alpha1=0.30, alpha2=0.20, alpha3=0.10, alpha4=0.20,
    min_particles=500, max_particles=2000,
    update_min_d=0.10, update_min_a=0.10,
    recovery_alpha_slow=0.001, recovery_alpha_fast=0.1,
    transform_tolerance=0.5)


def amcl_parameters(overrides=None):
    """AMCL_DEFAULTS, optionally overridden by robot.yaml `amcl:` (known numeric keys only)."""
    values = dict(AMCL_DEFAULTS)
    for key, value in (overrides or {}).items():
        if key not in AMCL_DEFAULTS:
            raise ValueError(f"amcl.{key} không được hỗ trợ")
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"amcl.{key} phải là số không âm")
        values[key] = type(AMCL_DEFAULTS[key])(value)
    if not 0 < values["laser_min_range"] < values["laser_max_range"]:
        raise ValueError("amcl: cần 0 < laser_min_range < laser_max_range")
    if not 0 < values["min_particles"] <= values["max_particles"]:
        raise ValueError("amcl: cần 0 < min_particles <= max_particles")
    return values


def footprint_data(values):
    if values is None:
        return None, 0.0
    if not isinstance(values, list) or len(values) != 4 or not all(
        type(v) in (float, int) and math.isfinite(v) and v > 0 for v in values
    ):
        raise ValueError("footprint_m cần [trước, sau, trái, phải], tính bằng mét")
    front, rear, left, right = values
    return [[front, left], [front, -right], [-rear, -right], [-rear, left]], min(values)


def parameters(config, robot):
    footprint, inscribed = footprint_data(robot.get("footprint_m"))
    radius = float(robot.get("inflation_radius", .30))
    scaling = float(robot.get("cost_scaling_factor", 10.))
    if not math.isfinite(radius) or radius <= inscribed or not math.isfinite(scaling) or scaling <= 0:
        raise ValueError("Kiểm tra inflation_radius và cost_scaling_factor")
    config["amcl"]["ros__parameters"].update(
        robot_model_type="nav2_amcl::DifferentialMotionModel", base_frame_id="base_link",
        odom_frame_id="odom", global_frame_id="map", scan_topic="/scan", set_initial_pose=False,
        **amcl_parameters(robot.get("amcl")))
    for name in ("local_costmap", "global_costmap"):
        local = name.startswith("local")
        params = config[name][name]["ros__parameters"]
        params.update(global_frame="odom" if local else "map", robot_base_frame="base_link",
                      resolution=.025, update_frequency=5. if local else 2.,
                      publish_frequency=2. if local else 1.,
                      plugins=["obstacle_layer" if local else "static_layer", "inflation_layer"])
        if footprint:
            params.pop("robot_radius", None)
            params.update(footprint=json.dumps(footprint), footprint_padding=.01)
        if local:
            params.update(rolling_window=True, width=3, height=3)
            params["obstacle_layer"] = dict(plugin="nav2_costmap_2d::ObstacleLayer",
                                            observation_sources="scan", scan=dict(
                                                topic="/scan", data_type="LaserScan", marking=True,
                                                clearing=True, obstacle_max_range=4.5, raytrace_max_range=5.0))
        else:
            params.update(track_unknown_space=True, rolling_window=False)
            params["static_layer"] = dict(plugin="nav2_costmap_2d::StaticLayer",
                                          map_subscribe_transient_local=True)
        params["inflation_layer"] = dict(plugin="nav2_costmap_2d::InflationLayer",
                                         inflation_radius=radius, cost_scaling_factor=scaling)

    controller = config["controller_server"]["ros__parameters"]
    controller.update(odom_topic="/odometry/filtered", controller_plugins=["FollowPath"])
    controller["FollowPath"] = dict(
        plugin="dwb_core::DWBLocalPlanner", min_vel_x=-.10, max_vel_x=.20, min_vel_y=0.,
        max_vel_y=0., max_vel_theta=.70, min_speed_xy=0., max_speed_xy=.20, min_speed_theta=0.,
        acc_lim_x=.35, acc_lim_y=0., acc_lim_theta=.45, decel_lim_x=-.35,
        decel_lim_y=0., decel_lim_theta=-.45, vx_samples=20, vy_samples=1, vtheta_samples=24,
        sim_time=1.7, linear_granularity=.025, angular_granularity=.025,
        transform_tolerance=.2, xy_goal_tolerance=.12, trans_stopped_velocity=.03,
        short_circuit_trajectory_evaluation=True, stateful=True,
        critics=["RotateToGoal", "Oscillation", "ObstacleFootprint", "GoalAlign", "PathAlign", "PathDist", "GoalDist"],
        RotateToGoal={"scale":32.}, ObstacleFootprint={"scale":.02}, GoalAlign={"scale":24., "forward_point_distance":.1},
        PathAlign={"scale":32., "forward_point_distance":.1}, PathDist={"scale":32.}, GoalDist={"scale":24.})
    config["velocity_smoother"]["ros__parameters"].update(
        max_velocity=[.20, 0., .70], min_velocity=[-.10, 0., -.70],
        max_accel=[.35, 0., .45], max_decel=[-.35, 0., -.45],
        odom_topic="/odometry/filtered", velocity_timeout=.20)
    config["bt_navigator"]["ros__parameters"].update(robot_base_frame="base_link", odom_topic="/odometry/filtered")
    config["behavior_server"]["ros__parameters"].update(robot_base_frame="base_link", max_rotational_vel=.70)
    return config, footprint, dict(inflation_radius=radius, inscribed_radius=inscribed, cost_scaling_factor=scaling)
