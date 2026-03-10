import subprocess
import sys

# Dictionary mapping service numbers to service files
service_files = {
    1: "fan_on.service",
    2: "publish_stats.service",
    3: "io_board.service",
    4: "masterconfigurator.service",
    5: "master_channel_one.service",
    6: "master_channel_two.service",
    7: "vigil.service",
    8: "geutebruck.service",
    9: "milestone.service",
    10: "ptz_camera_channel1.service",
    11: "ptz_camera_channel2.service",
    12: "milestone_channel1.service",
    13: "milestone_channel2.service",
    14: "genetec.service",
}


def install_service(service_file):
    # Copy the service file
    subprocess.run(["sudo", "cp", service_file, "/etc/systemd/system/"])
    subprocess.run(["sudo", "systemctl", "daemon-reload"])

    # Get service name without .service extension
    service_name = service_file.split(".")[0]

    # Stop and disable if exists
    try:
        subprocess.run(["sudo", "systemctl", "stop", service_name])
        subprocess.run(["sudo", "systemctl", "disable", service_name])
    except:
        pass

    # Enable and start service
    subprocess.run(["sudo", "systemctl", "enable", service_name])
    subprocess.run(["sudo", "systemctl", "start", service_name])
    print(f"Installed and started: {service_name}")


def main():
    # Check if we have any arguments
    if len(sys.argv) < 2:
        print("Usage: python install-services.py [all | service_numbers]")
        print("\nAvailable services:")
        for num, service in service_files.items():
            print(f"{num}: {service}")
        sys.exit(1)

    # Determine which services to install
    if sys.argv[1].lower() == "all":
        services_to_install = list(service_files.values())
    else:
        try:
            # Convert arguments to service numbers and get corresponding files
            numbers = [int(arg) for arg in sys.argv[1:]]
            services_to_install = [
                service_files[num] for num in numbers if num in service_files
            ]
        except (ValueError, KeyError):
            print("\nAvailable services:")
            for num, service in service_files.items():
                print(f"{num}: {service}")
            sys.exit(1)

    # Install each service
    for service in services_to_install:
        try:
            install_service(service)
        except Exception as e:
            print(f"Error installing {service}: {e}")

    print("Installation complete!")


if __name__ == "__main__":
    main()
