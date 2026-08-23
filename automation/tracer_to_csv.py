import subprocess
import csv
import time

def run_traceroute(domain):
    try:
        process = subprocess.Popen(
            ["tracert", domain],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            shell=True
        )

        output_lines = []
        for line in process.stdout:
            print(line.strip())  # Show output in real-time
            output_lines.append(line.strip())

        process.wait()  # Wait for the process to finish

        if "Trace complete." in "\n".join(output_lines):
            return "\n".join(output_lines)
        else:
            raise Exception("Traceroute did not complete successfully.")
    
    except Exception as e:
        return str(e)

def main():
    input_file = "M:\\NEW_ISP\\automation\\domins.txt"
    output_file = "traceroutes_good_internet_day_benghazi.csv"
    error_file = "tracer_to_csv_errors_good_internet_day_benghazi_results.log"
    
    with open(input_file, "r") as f:
        domains = [line.strip() for line in f if line.strip()]
    
    with open(output_file, "w", newline="") as csvfile, open(error_file, "w") as errfile:
        csv_writer = csv.writer(csvfile)
        csv_writer.writerow(["Domain", "Traceroute Output"])
        
        for domain in domains:
            print(f"\nStarting traceroute for {domain}...\n")
            output = run_traceroute(domain)
            
            if "Trace complete." in output:
                csv_writer.writerow([domain, output])
                print(f"\nSuccessfully traced {domain}\n")
            else:
                errfile.write(f"{domain}: {output}\n")
                print(f"\nError tracing {domain}, logged in errors.log\n")
            
            time.sleep(1)  # Prevent overwhelming the system

if __name__ == "__main__":
    main()
