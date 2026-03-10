# movetoptzposition.py
import sys
from onvif import ONVIFCamera
import time

# Get the camera credentials and PTZ values from command-line arguments
camera_ip = sys.argv[1]
username = sys.argv[2]
password = sys.argv[3]
pan = float(sys.argv[4])
tilt = float(sys.argv[5])
zoom = float(sys.argv[6])

#camera_ip = '192.168.5.208'
#username = 'admin'
#password = 'admin@123'
#pan = '0.135'
#tilt = '0.495048'
#zoom = '0.33333'

# Define the WSDL path
WSDL_PATH = "/home/pi/A1Fence/wsdl"

def move_absolute_ptz(camera, pan, tilt, zoom):
    # Create services
    media_service = camera.create_media_service()
    ptz = camera.create_ptz_service()
    
    # Get the first profile
    profiles = media_service.GetProfiles()
    if not profiles:
        raise Exception("No media profiles found")
    
    profile_token = profiles[0].token
    
    # Prepare the absolute move request
    move_request = {
        'ProfileToken': profile_token,
        'Position': {
            'PanTilt': {
                'x': pan,
                'y': tilt
            },
            'Zoom': {
                'x': zoom
            }
        },
        'Speed': {
            'PanTilt': {
                'x': 1.0,  # Max speed
                'y': 1.0
            },
            'Zoom': {
                'x': 1.0
            }
        }
    }
    
    # Execute the move command
    ptz.AbsoluteMove(move_request)

def main():
    try:
        # Initialize camera
        print("Connecting to camera...")
        mycam = ONVIFCamera(
            camera_ip, 
            80, 
            username, 
            password, 
            wsdl_dir=WSDL_PATH
        )
        
        print("Moving camera to position...")
        start_time = time.time()
        move_absolute_ptz(mycam, pan, tilt, zoom)
        execution_time = time.time() - start_time
        
        print(f"Camera moved successfully - Pan: {pan}, Tilt: {tilt}, Zoom: {zoom}")
        print(f"Command executed in {execution_time:.4f} seconds")
        
    except Exception as e:
        print(f"Error: {str(e)}")
        sys.exit(1)

if __name__ == '__main__':
    main()