// Shared ESP32-S3 firmware: Robot doan-drive (USB v2, sole motor owner) + IoT left-motor
// vibration monitoring (Wi-Fi SoftAP, MPU6500 0x68, HTTP POST). See iot_vibration.h.
// The Robot logic is compiled unchanged from ../robot_drive/robot_drive.ino.
#define DOAN_FIRMWARE_NAME "doan-drive-2.1.0-iot"
#include "iot_vibration.h"
// Built with -I<repo>/firmware (see build command in the firmware registry).
#include "robot_drive/robot_drive.ino"
