import sys
import json
from onvif import ONVIFCamera

WSDL_PATH = "/home/pi/A1Fence/wsdl"

def get_ptz_position(ip, port, username, password):
    try:
        camera = ONVIFCamera(ip, port, username, password, WSDL_PATH)
        media_service = camera.create_media_service()
        profiles = media_service.GetProfiles()
        
        if not profiles:
            return json.dumps({"error": "No profiles found"})

        profile_token = profiles[0].token
        ptz_service = camera.create_ptz_service()
        ptz_status = ptz_service.GetStatus({'ProfileToken': profile_token})

        if not hasattr(ptz_status, 'Position') or not ptz_status.Position:
            return json.dumps({"error": "PTZ position not available"})

        ptz_position = ptz_status.Position
        pan = ptz_position.PanTilt.x if ptz_position.PanTilt else None
        tilt = ptz_position.PanTilt.y if ptz_position.PanTilt else None
        zoom = ptz_position.Zoom.x if ptz_position.Zoom else None

        return json.dumps({'pan': pan, 'tilt': tilt, 'zoom': zoom})

    except Exception as e:
        return json.dumps({"error": str(e)})

if __name__ == "__main__":
    ip = sys.argv[1]
    port = int(sys.argv[2])
    username = sys.argv[3]
    password = sys.argv[4]
    #ip = '192.168.1.108'
    #port =80
    #username = 'admin'
    #password = 'admin@123'

    print(get_ptz_position(ip, port, username, password))
