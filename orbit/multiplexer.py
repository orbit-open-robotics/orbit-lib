#
# Multiplexer
#
from machine import Pin
from time import sleep, sleep_us

class Multiplexer:
    def __init__(self, sel_pin_nums, sig_pin_num):
        self.sel_pins = [Pin(sel_pin_nums[i], Pin.OUT) for i in range(len(sel_pin_nums))]
        self.sig_pin = Pin(sig_pin_num, Pin.IN, Pin.PULL_UP)
        
        self.values = [0] * 2 ** len(self.sel_pins)
        
    def get_values(self):
        for ch in range(16): # 16 input bits
            for bit, pin in enumerate(self.sel_pins):
                pin.value((ch >> bit) & 1) #
            sleep_us(5)
            self.values[ch] = 1 - self.sig_pin.value()
        return self.values
        

if __name__ == "__main__":
    sel_pin_nums = [4, 3, 2, 1]
    sig_pin_num = 0
    multiplexer = Multiplexer(sel_pin_nums=sel_pin_nums, sig_pin_num=sig_pin_num)
    
    while True:
        values = multiplexer.get_values()
        for i in range(len(values)):
            print(values[i], end=',')
        print()
        sleep(0.1)