#
# PlantWaterer
#
from machine import Pin
from time import sleep
from moisture_sensor import MoistureSensor


class PlantWaterer:
    def __init__(self,
                 moisture_sensor,
                 check_interval = 5,
                 water_plant_func = None,
                 watering_time = 5,
                 pump_pin = 16
                 ):
        self._moisture_sensor = moisture_sensor
        self._check_interval = check_interval
        self._water_plant_func = water_plant_func
        self._watering_time = watering_time
        self._pump = Pin(pump_pin, Pin.OUT)
    
    def start(self):
        sleep(1)
        
        while True:
            needs_water = self._moisture_sensor.needs_water()
            
            if needs_water:
                self._moisture_sensor.display_state('Watering...')
                print('Needs water')
                self.water_plant()
            else:
                self._moisture_sensor.display_state()
                print('Does not need water')
                
            sleep(self._check_interval)
    
    def water_plant(self):
        if self._water_plant_func is not None:
            self._water_plant_func()
            return
        
        print('--- Watering plant')
        self._pump.on()
        sleep(self._watering_time)
        self._pump.off()
        sleep(2)
        
        
        
if __name__ == '__main__':
    sensor = MoistureSensor(
        oled_sda_pin = 0,
        oled_scl_pin = 1,
        check_interval = 0.5, # Not used by waterer
        led_pin = 6,
        buzzer_pin = 22)
    waterer = PlantWaterer(
        moisture_sensor = sensor,
        check_interval = 5,
        watering_time = 5,
        pump_pin = 16)
    waterer.start()
