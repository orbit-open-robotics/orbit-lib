__version__ = '2026.12.30'


__library_files__=[
    'Buzzer',
    'Led',
    'BLEServer',
    'BLEClient',
    'WebClient',
    'DistanceSensor',
    'InertialSensor',
    'ServoMotor',
    'PWMServoMotor',
    'ServoBase',
    'Oled',
    'Tester',
    'JoystickController',
    'DriveTrain',
    'RCBaseBot',
    'partial',
    'encode_list',
    'decode_list',
    'RobotAccessory',
    'LaserTarget',
    'Laser',
    'Lifter',
    'Gripper',
    'Flipper',
    'PanTilt',
    'Trigger',
    'LEDStrip',
    'Noggin',
    'BallLauncher',
    'DisplayBase',
    'ILI9341Display',
    'ST7735Display',
    'SecretsReader',
    'WifiConnector',
    'Keyboard',
    'Timbre',
    'Song',
    'SongPlayer',
    'Piano',
    'MoistureSensor',
    'PlantWaterer'
    ]

def show_library() -> None:
    print(f'ORBIT Library Version {__version__}')
    for library_file in __library_files__:
        print(library_file)

def version() -> str:
    return __version__
