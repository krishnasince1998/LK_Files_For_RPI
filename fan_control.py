import pigpio

fan_pin = pigpio.pi()
fan_pin.set_mode(18,pigpio.OUTPUT)
fan_pin.write(18,pigpio.HIGH)