import subprocess
import os

def configure_network(network_address, netmask, gateway, interface='eth0'):
    """
    Configures the network settings for eth0 with a static IP address.

    Args:
        network_address (str): The static IP address to assign to eth0.
        netmask (str): The subnet mask for the network.
        gateway (str): The gateway IP address.
        interface (str): The network interface to configure (default is 'eth0').

    Raises:
        subprocess.CalledProcessError: If the command to configure the network or reboot the system fails.
    """
    config_path = '/etc/network/interfaces'
    backup_path = '/etc/network/interfaces.backup'

    # Backup the existing config
    try:
        subprocess.run(['sudo', 'cp', config_path, backup_path], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error during backup: {e}")
        raise

    # Create new configuration
    new_config = f"""
auto {interface}
iface {interface} inet static
    address {network_address}
    netmask {netmask}
    gateway {gateway}
"""

    # Write updated configuration
    try:
        with open(config_path, 'w') as file:
            file.write(new_config)
    except IOError as e:
        print(f"Error writing to {config_path}: {e}")
        raise

    print(f"IP address changed to {network_address} on {interface}. Rebooting now...")

    # Reboot the system
    try:
        subprocess.run(['sudo', 'reboot'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error during reboot: {e}")
        raise

if __name__ == "__main__":
    configure_network("192.168.5.151", "255.255.255.0", "192.168.5.1")
    print("Task Completed")