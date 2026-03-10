import subprocess


def install_libraries():
    libraries = ["paho-mqtt", "tqdm", "flask"]
    for lib in libraries:
        subprocess.check_call(
            ["sudo", "apt-get", "install", "-y", f"python3-{lib}"])


if __name__ == "__main__":
    install_libraries()
