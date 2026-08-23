import subprocess
import time
import csv
import sys
from contextlib import suppress

def tracert(domain):
    cmd = f"tracert {domain}"
    result = subprocess.run(
        cmd,
        shell=False,
        capture_output=True,
        text=True
    )
    return result.stdout + result.stderr  # Combine stdout and stderr

if __name__ == "__main__":
    domain = input("Enter the domain you want to scan: ")
    
    start_time = time.time()
    try:
        result = tracert(domain)
        
        csv_file = open("tracert_result.csv", "w", newline='', encoding='utf-8')
        csv_writer = csv.writer(csv_file, delimiter=',')
        
        # Write the header
        csv_writer.writerow([domain])
        csv_writer.writerow([""])
        
        # Split output into lines and write to CSV
        row = [line.strip() for line in result.split('\n')]
        for r in row:
            csv_writer.writerow([r])
            
        csv_file.close()
    except subprocess.CalledProcessError as e:
        with suppress_stdout():
            print("An error occurred during scanning.")
        raise
            
    # Calculate scan time
    scan_time = time.time() - start_time
    minutes, seconds = divmod(scan_time, 60)
    
    print(f"Scanning completed in {minutes:.2f} minutes and {seconds:.2f} seconds")
    print("Results are in tracert_result.csv")

    # Print loading indicator while scanning
    print("\r", end="")
    print("[", "•", "•", "•", "]", sep="", end="\r")  # Spinner
    time.sleep(1)
    print("", file=sys.stderr)  # Clear spinner