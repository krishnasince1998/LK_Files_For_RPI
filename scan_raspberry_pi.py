import sys
import json
from scapy.all import ARP, Ether, srp

def scan_raspberry_pi(ip_range):
    def scan(ip_range):
        arp_request = ARP(pdst=ip_range)
        broadcast = Ether(dst="ff:ff:ff:ff:ff:ff")
        arp_request_broadcast = broadcast / arp_request

        answered_list = srp(arp_request_broadcast, timeout=10, verbose=False)[0]
        devices = []

        for sent, received in answered_list:
            devices.append({'ip': received.psrc, 'mac': received.hwsrc})

        return devices

    scanned_devices = scan(ip_range)

    # Filter only Raspberry Pi MAC addresses (Modify MAC prefix if needed)
    filtered_devices = [device['ip'] for device in scanned_devices if device['mac'].lower().startswith('d8:3a:dd')]

    print(json.dumps({"raspberry_pi_ips": filtered_devices}))  # Print JSON response

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No IP range provided"}))
        sys.exit(1)

    ip_range = sys.argv[1]
    scan_raspberry_pi(ip_range)
### testing purpose only
