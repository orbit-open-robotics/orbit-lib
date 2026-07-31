#
# BallLauncher
#
# Version: 1.00
# Date: 2026-07-29
# Author: Sam Linton
# Description: A class that runs the ball launcher
#
from orbit.robot_accessory import RobotAccessory
from orbit.pwm_servo_motor import PWMServoMotor
from orbit.joystick_controller import JOYSTICK_RIGHT_BUTTON
from machine import Pin
from time import sleep

class BallLauncher(RobotAccessory):
    ANGLE_LOAD : float = 180.0
    ANGLE_RELEASE : float = 55.0

    def __init__(self, pin: int = 16) -> None:
        self._servo = PWMServoMotor(pin = pin)
        self._servo.set_angle(BallLauncher.ANGLE_LOAD)
    
    def interpret(self, message) -> None:
        """Interpret JoystickController message"""
        values = message.split(',')
        
        flag = 1 - int(values[JOYSTICK_RIGHT_BUTTON])
        if flag == 1: self.launch()
        
    def launch(self):
        print('launch!')
        self._servo.set_angle(BallLauncher.ANGLE_RELEASE)
        sleep(2)
        self._servo.set_angle(BallLauncher.ANGLE_LOAD)
        
if __name__ == '__main__':
    ball_launcher = BallLauncher()
    
    ball_launcher.launch()

