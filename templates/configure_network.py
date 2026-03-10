import subprocess
import os
import time

def configure_network(network_address, netmask, gateway):
    """
    Direct network configuration for Raspberry Pi
    """
    # Calculate CIDR notation (255.255.255.0 -> /24)
    cidr = sum(bin(int(x)).count('1') for x in netmask.split('.'))
    
    # Method 1: Direct interface configuration
    try:
        # Set IP address directly
        subprocess.run(['sudo', 'ip', 'addr', 'add', f'{network_address}/{cidr}', 'dev', 'eth0'], check=True)
        subprocess.run(['sudo', 'ip', 'route', 'add', 'default', 'via', gateway, 'dev', 'eth0'], check=True)
        
        # Make changes persistent by writing to rc.local
        with open('/etc/rc.local', 'r') as f:
            content = f.read()
        
        # Check if our commands already exist
        if f'ip addr add {network_address}/{cidr} dev eth0' not in content:
            with open('/etc/rc.local', 'w') as f:
                # Insert our commands just before 'exit 0'
                new_content = content.replace(
                    'exit 0',
                    f'ip addr add {network_address}/{cidr} dev eth0\n'
                    f'ip route add default via {gateway} dev eth0\n'
                    'exit 0'
                )
                f.write(new_content)
        
        # Set DNS (write to resolv.conf)
        with open('/etc/resolv.conf', 'w') as f:
            f.write(f"nameserver 8.8.8.8\nnameserver 8.8.4.4\n")
        
        print("Network configured successfully!")
        print(f"IP Address: {network_address}")
        print(f"Netmask: {netmask} (/{cidr})")
        print(f"Gateway: {gateway}")
        print("\nChanges will persist after reboot.")
        return True
        
    except Exception as e:
        print(f"Error configuring network: {str(e)}")
        return False

if __name__ == "__main__":
    # Configuration parameters
    new_ip = "192.168.5.130"
    new_netmask = "255.255.255.0"
    new_gateway = "192.168.5.1"
    
    print(f"Configuring network with IP: {new_ip}")
    
    if configure_network(new_ip, new_netmask, new_gateway):
        print("\nConfiguration successful! You may need to reconnect.")
    else:
        print("\nConfiguration failed. Trying alternative method...")
        # Fallback to direct ifconfig method
        try:
            subprocess.run(['sudo', 'ifconfig', 'eth0', new_ip, 'netmask', new_netmask], check=True)
            subprocess.run(['sudo', 'route', 'add', 'default', 'gw', new_gateway], check=True)
            print("Network configured using ifconfig (temporary)")
            print("Note: These changes won't persist after reboot")
        except Exception as e:
            print(f"Final error: {str(e)}")
            print("\nComplete configuration failure.")
            print("Please configure manually using:")
            print(f"sudo ip addr add {new_ip}/{sum(bin(int(x)).count('1') for x in new_netmask.split('.'))} dev eth0")
            print(f"sudo ip route add default via {new_gateway}")