#
# PanTilt
#
# Version: 1.00
# Date: 2026-09-4
# Author: Sam Linton
#
# Description: A class that runs a pan-tilt device
#
from orbit.joystick_controller import JOYSTICK_RIGHT_BUTTON
from orbit.joystick_controller import JOYSTICK_MIN, JOYSTICK_MAX
from orbit.joystick_controller import JOYSTICK_LEFT_X, JOYSTICK_LEFT_Y
from orbit.pwm_servo_motor import PWMServoMotor
from orbit.robot_accessory import RobotAccessory
import uasyncio as asyncio

class PanTilt(RobotAccessory):
    """Implement pan mechanism"""
        
    def __init__(
        self,
        pan_pin: int = 16,
        tilt_pin: int = 17) -> None:
        """Initializer

        Pan angle goes from angle_start = -90 to angle_end = 90

        Args:
            servo - PWMServoMotor, subclass of ServoMotor
        """
        self._pan_servo: PWMServoMotor = PWMServoMotor(
            pin = pan_pin,
            raw_angle_0 = 90.0,
            sign = 1,
            angle_start = -90.0,
            angle_end = 90.0,
            angle_home = 0.0)
        
        self._tilt_servo: PWMServoMotor = PWMServoMotor(
            pin = tilt_pin,
            raw_angle_0 = 0.0,
            sign = 1,
            angle_start = 0.0,
            angle_end = 45.0,
            angle_home = 0.0)
        
    def initialize(self) -> None:
        self.home()
        
    def home(self, time: float = 0.0, angle_inc: float = 1.0) -> None:
        """Pan and Tilt to home positions"""
        self._pan_servo.home(time = time, angle_inc = angle_inc)
        self._tilt_servo.home(time = time, angle_inc = angle_inc)
        
    def pan_right(self, time: float = 0.0, angle_inc: float = 1.0) -> None:
        """Pan all the way to the right"""
        self._pan_servo.move_to_end(time = time, angle_inc = angle_inc)
        
    def pan_left(self, time: float = 0.0, angle_inc: float = 1.0) -> None:
        """Pan all the way to the left"""
        self._pan_servo.move_to_start(time = time, angle_inc = angle_inc)
            
    def start_pan_right(self) -> None:
        self._pan_servo.start_increasing()
  
    def start_pan_left(self) -> None:
        self._pan_servo.start_decreasing()
        
    def tilt_up(self, time: float = 0.0, angle_inc: float = 1.0) -> None:
        """Tilt up all the way"""
        self._tilt_servo.move_to_end(time = time, angle_inc = angle_inc)
        
    def tilt_down(self, time: float = 0.0, angle_inc: float = 1.0) -> None:
        """Tilt down all the way"""
        self._tilt_servo.move_to_start(time = time, angle_inc = angle_inc)
            
    def start_tilt_up(self) -> None:
        self._tilt_servo.start_increasing()
  
    def start_tilt_down(self) -> None:
        self._tilt_servo.start_decreasing()
        
    def stop_pan(self) -> None:
        self._pan_servo.stop()
        
    def stop_tilt(self) -> None:
        self._tilt_servo.stop()
        
    def off(self) -> None:
        self._pan_servo.off()
        self._tilt_servo.off()
        
    def interpret(self, message) -> None:
        """Interpret message from JoystickController"""
        values = message.split(',')
        
        flag = 1 - int(values[JOYSTICK_RIGHT_BUTTON])
        if flag == 0:
            self.stop_pan()
            self.stop_tilt()
            return
        
        value = int(values[JOYSTICK_LEFT_Y])
        if value > 0.2 * JOYSTICK_MAX:
            self.start_pan_left()
        elif value < 0.2 * JOYSTICK_MIN:
            self.start_pan_right()
        else:
            self.stop_pan()
        
        value = int(values[JOYSTICK_LEFT_X])
        if value > 0.2 * JOYSTICK_MAX:
            self.start_tilt_down()
        elif value < 0.2 * JOYSTICK_MIN:
            self.start_tilt_up()
        else:
            self.stop_tilt()
        
    async def run_loop(self) -> None:
        print('pan run_loop')
        await asyncio.gather(
            self._pan_servo.run_loop(),
            self._tilt_servo.run_loop()
        )   
        
    def stop_loop(self) -> None:
        self._pan_servo.stop_loop()
        self._tilt_servo.stop_loop()
        
        
if __name__ == '__main__':
    from time import sleep
    
    pan_tilt = PanTilt()
    pan_tilt.home()
    
    # Test variables
    time:float = 0.5
    angle_inc: float = 1.0
    
    sleep(2)
    
    pan_tilt.off()
