#
# Trigger
#
from orbit.joystick_controller import JOYSTICK_LEFT_BUTTON
from orbit.joystick_controller import JOYSTICK_RIGHT_BUTTON
from orbit.pwm_servo_motor import PWMServoMotor
from orbit.robot_accessory import RobotAccessory
import uasyncio as asyncio
from time import sleep

# Trigger vertical = 80 deg 
RELEASE_ANGLE = 0

class Trigger(RobotAccessory):
    def __init__(
        self,
        pin: int = 18,
        release_angle: float = 0,
        cocked_angle: float = 90)-> None:
        self._trigger_servo: PWMServoMotor = PWMServoMotor(
            pin = pin,
            raw_angle_0 = 0,
            sign = 1,
            angle_start = cocked_angle,
            angle_end = release_angle,
            angle_home = cocked_angle)
        
    def initialize(self):
        self._trigger_servo.move_to_start()
        self._trigger_servo.off()
        
    def release(self):
        self._trigger_servo.move_to_end()
        sleep(0.5)
        self._trigger_servo.move_to_start()
        sleep(1)
        self._trigger_servo.off()
        
        
    def interpret(self, message) -> None:
        """Interpret message from JoystickController"""
        values = message.split(',')
        
        flag_right = 1 - int(values[JOYSTICK_RIGHT_BUTTON])
        flag_left = 1 - int(values[JOYSTICK_LEFT_BUTTON])
        if flag_right == 1 and flag_left == 1:
            self.release()
        
    
if __name__ == '__main__':
    trigger = Trigger()
    trigger.initialize()
    trigger.release()
    