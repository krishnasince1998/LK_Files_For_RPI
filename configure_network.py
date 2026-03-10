import subprocess
import configparser
import os

def configure_network(network_address, netmask, gateway):
    """
    Configures the network settings for eth0 by modifying the NetworkManager connection file.

    Args:
        network_address (str): The static IP address to assign to eth0.
        netmask (str): The subnet mask for the network.
        gateway (str): The gateway IP address.

    Raises:
        subprocess.CalledProcessError: If the command to configure the network or restart NetworkManager fails.
    """
    # NetworkManager connection file path
    conn_file = '/etc/NetworkManager/system-connections/Wired connection 1.nmconnection'
    
    # Create a backup of the original file
    try:
        subprocess.run(['sudo', 'cp', conn_file, f'{conn_file}.bak'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Failed to create backup: {e}")
        raise

    # Calculate the CIDR notation from netmask (simplified)
    cidr = sum(bin(int(x)).count('1') for x in netmask.split('.'))
    
    # Read the existing connection file
    config = configparser.ConfigParser()
    try:
        with open(conn_file, 'r') as f:
            config.read_file(f)
    except IOError as e:
        print(f"Error reading connection file: {e}")
        raise

    # Update the IPv4 settings
    if 'ipv4' in config:
        config['ipv4']['address1'] = f"{network_address}/{cidr},{gateway}"
        # Remove address2 if it exists
        if 'address2' in config['ipv4']:
            del config['ipv4']['address2']
        config['ipv4']['method'] = 'manual'
    
    # Write the changes back to the file
    try:
        with open(conn_file, 'w') as f:
            config.write(f)
        # Set correct permissions (NetworkManager requires 600)
        os.chmod(conn_file, 0o600)
    except IOError as e:
        print(f"Error writing connection file: {e}")
        raise

    # Restart NetworkManager to apply changes
    try:
        subprocess.run(['sudo', 'systemctl', 'restart', 'NetworkManager'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Failed to restart NetworkManager: {e}")
        raise

if __name__ == "__main__":
    configure_network("192.168.5.151", "255.255.255.0", "192.168.5.1")
    print("Task Completed")