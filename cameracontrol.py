
## new code continuous move 

import sys
import time
from onvif import ONVIFCamera

# Define WSDL Path (Update this path to where your WSDL files are stored on Windows)
WSDL_PATH = "/home/pi/A1Fence/wsdl"  # Example: "C:\\Users\\YourUsername\\wsdl"

# Camera Credentials
#camera_ip = "192.168.1.108"
#username = "admin"
#password = "admin@123"
#movement = "right"  # Movement direction (left, right, up, down, zoom_in, zoom_out)

# Uncomment below to use command-line arguments
camera_ip = sys.argv[1]
username = sys.argv[2]
password = sys.argv[3]
movement = sys.argv[4]

def connect_camera(ip, username, password):
    """Connect to the ONVIF Camera"""
    camera_port = 80
    return ONVIFCamera(ip, camera_port, username, password, wsdl_dir=WSDL_PATH)

def get_ptz_profile(camera):
    """Get the PTZ profile"""
    media = camera.create_media_service()
    profiles = media.GetProfiles()
    if not profiles:
        raise Exception("No media profiles found")
    
    profile = profiles[0]
    ptz = camera.create_ptz_service()
    return ptz, profile

def continuous_move(ptz, profile, x_speed=0, y_speed=0, zoom_speed=0):
    """Move the camera continuously"""
    try:
        request = ptz.create_type('ContinuousMove')
        request.ProfileToken = profile.token
        request.Velocity = {"PanTilt": {"x": x_speed, "y": y_speed}, "Zoom": {"x": zoom_speed}}
        ptz.ContinuousMove(request)
    except Exception as e:
        print(f"Error during ContinuousMove: {e}")

def stop_movement(ptz, profile):
    """Stop the camera movement"""
    try:
        request = ptz.create_type("Stop")
        request.ProfileToken = profile.token
        ptz.Stop(request)
    except Exception as e:
        print(f"Error stopping camera: {e}")

def move_camera(movement):
    """Handle movement based on direction"""
    try:
        camera = connect_camera(camera_ip, username, password)
        ptz, profile = get_ptz_profile(camera)

        speed = 1  # Adjust speed for smoother movement

        if movement == "left":
            continuous_move(ptz, profile, x_speed=-speed)
        elif movement == "right":
            continuous_move(ptz, profile, x_speed=speed)
        elif movement == "up":
            continuous_move(ptz, profile, y_speed=speed)
        elif movement == "down":
            continuous_move(ptz, profile, y_speed=-speed)
        elif movement == "zoom_in":
            continuous_move(ptz, profile, zoom_speed=speed)
        elif movement == "zoom_out":
            continuous_move(ptz, profile, zoom_speed=-speed)
        elif movement == "stop":
            stop_movement(ptz, profile)
        else:
            print("Invalid movement command")

        # Wait for 10 milliseconds (0.01 seconds)
        time.sleep(0.2)

        # Stop the camera movement after the delay
        stop_movement(ptz, profile)

    except Exception as e:
        print(f"Error moving camera: {e}")

move_camera(movement)
## new code continuous move 


'''
## old code static move
import sys
import time
from onvif import ONVIFCamera

# Define the WSDL path
WSDL_PATH = "/home/pi/A1Fence/wsdl"  # Your custom WSDL path

# Camera credentials
#camera_ip = "192.168.1.108"
#username = "admin"
#password = "admin@123"
#movement = "right"  # Movement direction (left, right, up, down, zoom_in, zoom_out)
# Uncomment below to use command-line arguments
camera_ip = sys.argv[1]
username = sys.argv[2]
password = sys.argv[3]
movement = sys.argv[4]
# Function to connect to the ONVIF camera
def connect_camera(ip, username, password):
    camera_port = 80  # Default ONVIF port
    return ONVIFCamera(ip, camera_port, username, password, wsdl_dir=WSDL_PATH)

# Function to get the PTZ profile
def get_ptz_profile(camera):
    media = camera.create_media_service()
    profiles = media.GetProfiles()
    if not profiles:
        raise Exception("⚠ No media profiles found!")

    profile = profiles[0]  # Select the first available profile
    ptz = camera.create_ptz_service()
    #print(f"✅ Using Profile Token: {profile.token}")
    return ptz, profile

# Function to get PTZ movement limits
def get_ptz_limits(ptz, profile):
    try:
        config_options = ptz.GetConfigurationOptions({'ConfigurationToken': profile.PTZConfiguration.token})
        pan_min = config_options.Spaces.AbsolutePanTiltPositionSpace[0].XRange.Min
        pan_max = config_options.Spaces.AbsolutePanTiltPositionSpace[0].XRange.Max
        tilt_min = config_options.Spaces.AbsolutePanTiltPositionSpace[0].YRange.Min
        tilt_max = config_options.Spaces.AbsolutePanTiltPositionSpace[0].YRange.Max
        zoom_min = config_options.Spaces.AbsoluteZoomPositionSpace[0].XRange.Min
        zoom_max = config_options.Spaces.AbsoluteZoomPositionSpace[0].XRange.Max
        return pan_min, pan_max, tilt_min, tilt_max, zoom_min, zoom_max
    except Exception as e:
        print(f"⚠ Error fetching PTZ limits: {e}")
        return -1.0, 1.0, -1.0, 1.0, 0.0, 1.0  # Default limits

# Function to get the current PTZ position
def get_current_position(ptz, profile):
    try:
        status = ptz.GetStatus({"ProfileToken": profile.token})
        pan = status.Position.PanTilt.x
        tilt = status.Position.PanTilt.y
        zoom = status.Position.Zoom.x
        return pan, tilt, zoom
    except Exception as e:
        print(f"⚠ Error fetching PTZ position: {e}")
        return 0.0, 0.0, 0.0  # Default position if error occurs

# Function to move the camera to an absolute position
def absolute_move(ptz, profile, pan, tilt, zoom, pan_speed=1.0, tilt_speed=1.0, zoom_speed=1.0):
    try:
        request = ptz.create_type("AbsoluteMove")
        request.ProfileToken = profile.token
        request.Position = {"PanTilt": {"x": pan, "y": tilt}, "Zoom": {"x": zoom}}
        request.Speed = {"PanTilt": {"x": pan_speed, "y": tilt_speed}, "Zoom": {"x": zoom_speed}}
        
        ptz.AbsoluteMove(request)
        #print(f"✅ Moved to Pan: {pan}, Tilt: {tilt}, Zoom: {zoom}")
    
    except Exception as e:
        print(f"⚠ Error during AbsoluteMove: {e}")

# Function to move the camera based on the given movement direction
def move_camera(movement):
    try:
        camera = connect_camera(camera_ip, username, password)
        ptz, profile = get_ptz_profile(camera)

        # Get PTZ movement limits
        pan_min, pan_max, tilt_min, tilt_max, zoom_min, zoom_max = get_ptz_limits(ptz, profile)
        #print(f"🔍 PTZ Limits: Pan [{pan_min}, {pan_max}], Tilt [{tilt_min}, {tilt_max}], Zoom [{zoom_min}, {zoom_max}]")

        # Delay to ensure the camera is ready
        time.sleep(1)

        pan, tilt, zoom = get_current_position(ptz, profile)

        move_step = 0.1  # Step size for movement
        zoom_step = 0.1  # Step size for zoom

        # Adjust movement within the allowed range
        if movement == "left":
            pan = max(pan_min, pan - move_step)
        elif movement == "right":
            pan = min(pan_max, pan + move_step)
        elif movement == "up":
            tilt = min(tilt_max, tilt + move_step)
        elif movement == "down":
            tilt = max(tilt_min, tilt - move_step)
        elif movement == "zoom_in":
            zoom = min(zoom_max, zoom + zoom_step)
        elif movement == "zoom_out":
            zoom = max(zoom_min, zoom - zoom_step)
        else:
            print("⚠ Invalid movement command")
            return

        absolute_move(ptz, profile, pan, tilt, zoom)

    except Exception as e:
        print(f"⚠ Error moving camera: {e}")

# Execute camera movement
move_camera(movement)

## old code static move
'''