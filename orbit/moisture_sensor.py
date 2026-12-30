#
# MoistureSensor
# Can be a standalone sensor with alerts, or
# used by a Waterer device
#
from machine import Pin, ADC, I2C
from time import sleep, sleep_ms
from ssd1306 import SSD1306_I2C
from orbit.buzzer import Buzzer

DRY_RAW = 54_000      # reading in dry air
WET_RAW = 21_000      # reading in water

class MoistureSensor:
    def __init__(self,
                 sensor_pin = 26,
                 check_interval = 5,
                 moist_level = 45,
                 dry_level = 30,
                 display_state_func = None,
                 oled_sda_pin = None,
                 oled_scl_pin = None,
                 oled_i2c_num = 0,
                 buzzer_pin = None,
                 led_pin = None):
        self._sensor = ADC(Pin(sensor_pin))
        self._check_interval = check_interval
        self._moist_level = moist_level
        self._dry_level = dry_level
        self._display_state_func = display_state_func
        self._oled = None
        self._buzzer = None
        
        if oled_sda_pin is not None or oled_scl_pin is not None:
            i2c = I2C(oled_i2c_num, scl=Pin(oled_scl_pin), sda=Pin(oled_sda_pin), freq=200_000)
            self._oled = SSD1306_I2C(128, 64, i2c)
            
        if buzzer_pin is not None:
            self._buzzer = Buzzer(pin = buzzer_pin)
        
        if led_pin is not None:
            self._led = Pin(led_pin, Pin.OUT)
        else:
            try:
                self._led = Pin("LED", Pin.OUT)
            except Exception:
                self._led = Pin(25, Pin.OUT)
        
    @property
    def moist_level(self):
        return self._moist_level
    
    @moist_level.setter
    def moist_level(self, value):
        if value < 0 or value > 100:
            raise ValueError("moist_level must be between 0 and 100")
        self._moist_level = value
               
    def get_raw_value(self):
        num_samples = 5
        raw = 0
        for i in range(num_samples):
            raw += self._sensor.read_u16()
            sleep_ms(10)
        return raw // num_samples
    
    def get_moisture(self):
        raw = self.get_raw_value()
        return int(max(0, min(100, 100 * (DRY_RAW - raw) / (DRY_RAW - WET_RAW))))
    
    def needs_water(self, moisture = None):
        if moisture is None: moisture = self.get_moisture()
        return moisture < self._moist_level
            
    def display_state(self, message = None):
        moisture = self.get_moisture()
        needs_water = self.needs_water(moisture)
            
        # User provided callback
        if self._display_state_func is not None:
            self.__display_state_func(needs_water)
            return
        
        # LED
        if needs_water:
            self._led.on()
        else:
            self._led.off()
        
        # OLED
        if self._oled is not None:
            self._oled.fill(0)
            self._oled.text(f'Moisture: {moisture}%', 7, 8)
            if needs_water:
                self._oled.text(f'Needs Water!', 7, 24)
                
            if message:
                self._oled.text(f'{message}', 7, 40)
            self._oled.show()
            
        # Buzzer
        if self._buzzer is not None and needs_water:
            self._buzzer.begin_sound()
            
    def monitor(self):
        while True:
            self.display_state()
            
            # For debugging
            raw_value = self.get_raw_value()
            moisture = self.get_moisture()
            needs_water = self.needs_water(moisture)
            print(f'{raw_value} {moisture} {needs_water}')
            
            sleep(self._check_interval)

if __name__ == "__main__":
    sensor = MoistureSensor(
        oled_sda_pin = 0,
        oled_scl_pin = 1,
        check_interval = 0.5,
        led_pin = 6,
        buzzer_pin = 22)
    sensor.monitor()

            
