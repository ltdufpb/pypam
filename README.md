# PyPAM - Online Python Editor

A secure, web-based Python environment for students to write and execute code, made first for phones.

- **Programs run in rootless Podman containers**: no Docker, no root.
- **Scientific packages**: NumPy, SciPy, pandas, scikit-learn, scikit-image, statsmodels, SymPy, matplotlib, Pillow, PuLP (CBC, GLPK, HiGHS and SCIP solvers) and OR-Tools.
- **Pictures** from matplotlib, turtle, Pillow and tkinter appear below the terminal while the program runs.
- **Files stay on the student's device**, in the browser. Programs can open and save them. The server keeps nothing.
- **Step-by-step view** of the last execution, with the same inputs, by [python-program-visualizer](../python-program-visualizer).

## 💻 Running on your computer

You need Linux with `podman`, `python3-venv` and `make`, and the visualizer cloned beside this folder, as `../python-program-visualizer`.

```bash
make setup   # Python packages, and the Podman socket of your user
make image   # the images that run the programs: about 900 MB, a few minutes
echo 'admin:choose_a_password' | .venv/bin/python hash_passwords.py > admin.txt
echo 'student:choose_a_password' | .venv/bin/python hash_passwords.py > students.txt
make run     # http://localhost:8000
make test    # all the tests
```

## 📦 Adding packages

1. Write the package and its version in `sandbox/requirements.txt`.
2. Run `make image`.

The new image replaces the one in use only if every package can be imported and every solver gives the right answer. PyPAM does not need to restart. Only packages with ready-made wheels are accepted, because the image has no compiler. If a package needs a system library, add it to `sandbox/Containerfile.heavy`.

## 🗂️ Organization

| Folder | Content |
| :--- | :--- |
| `pypam/` | the server; `pypam/web/` has what the browser receives |
| `sandbox/` | the two images and what runs inside the containers |
| `nginx/`, `cert.sh` | HTTPS |
| `tests/` | automated tests |

Limits are in `pypam/config.py`. PyPAM chooses the image from the modules that a program imports:

| | Light image | Heavy image |
| :--- | :--- | :--- |
| Used for | the standard library only | installed packages, turtle and tkinter |
| Memory: run / step by step | 32 MB / 64 MB | 256 MB / 256 MB |
| CPU | 0.2 | 0.5 |
| Processes | 15 | 64 |

---

## 🚀 Deployment Instructions

### 1. Prerequisites (Debian 13)
```bash
sudo apt install podman uidmap passt slirp4netns fuse-overlayfs dbus-user-session systemd-container python3-venv make git unattended-upgrades
sudo adduser --disabled-password --gecos "" pypam   # an account only for PyPAM, without sudo
grep pypam /etc/subuid /etc/subgid                  # each file must have a line for pypam
sudo loginctl enable-linger pypam                   # keeps its Podman available without a login
```
`unattended-upgrades` installs security updates. They matter because containers share the kernel of the server.

#### Disk
The images take about 900 MB, and rebuilding needs space for two of them, plus temporary files. If `/home` is small, keep them in another volume. For example, in a server that does not use Docker anymore, its volume can be reused. **Check its content first**, with the first line below.
```bash
systemctl is-active docker; sudo ls -la /var/lib/docker; df -h /var/lib/docker   # only look
sudo install -d -o pypam -g pypam -m 700 /var/lib/docker/pypam /var/lib/docker/pypam/tmp
sudo chmod 711 /var/lib/docker
sudo -u pypam mkdir -p /home/pypam/.config/containers
printf '[storage]\ndriver = "overlay"\ngraphroot = "/var/lib/docker/pypam/storage"\n' | sudo -u pypam tee /home/pypam/.config/containers/storage.conf
```

### 2. Initial Setup
Enter the account of PyPAM **with its own session**, which Podman needs (`sudo -u` is not enough):
```bash
sudo machinectl shell pypam@
```
There:
```bash
git clone https://github.com/ltdufpb/pypam.git
cd pypam
make setup
TMPDIR=/var/lib/docker/pypam/tmp make image   # without TMPDIR if you did not change the disk
```
> The visualizer must be published first. In `requirements.txt`, replace `-e ../python-program-visualizer` with the address and tag of its repository, such as `python-program-visualizer @ git+https://github.com/<owner>/python-program-visualizer@v1.1.0`.

### 3. Initial Configuration
PyPAM requires an administrator account and a student list. All passwords must be hashed before being placed in the final configuration files.

#### Create Administrator
Use the hashing filter to create the `admin.txt` file. **Use single quotes** to prevent your shell from interpreting special characters (like `$` or `&`):
```bash
echo 'admin:your_complex_password_here' | .venv/bin/python hash_passwords.py > admin.txt
```

#### Create Student List
If you have a table of students (e.g., `students_table.txt` where the 2nd column is the ID), use the pipe-and-filter workflow:
```bash
cat students_table.txt | python3 create_student_passwords.py | .venv/bin/python hash_passwords.py > students.txt
```
This parses the IDs, generates passwords (ID reversed), hashes them, and saves the result to `students.txt`. All files follow the `user:pass_or_hash` colon-separated format.

### 4. Install the Systemd Service
From an account with sudo, in the folder of PyPAM. The service ensures the app starts on boot and restarts automatically if it crashes.
```bash
# Copy the example and edit it: set User, Group and the paths
# (the number of the user, shown by `id -u pypam`, appears three times)
cp pypam.service.example pypam.service
nano pypam.service

# Copy the service file to the system directory
sudo cp pypam.service /etc/systemd/system/

# Reload systemd and enable the service
sudo systemctl daemon-reload
sudo systemctl enable pypam

# Start the service
sudo systemctl start pypam
```

### 5. Enable HTTPS (Recommended)
PyPAM uses **nginx** with a free **Let's Encrypt** certificate.

#### Before you start
- Point your domain to the server.
- Open ports **80** and **443** in the server's firewall, and keep port 80 open: certificate renewals use it.
  ```bash
  sudo ufw allow 80/tcp
  sudo ufw allow 443/tcp
  sudo ufw status
  ```
- If your provider also has a firewall in its control panel, open the two ports there too.

> **Oracle Cloud (OCI):** ufw is not enough; the ports must also be open in the OCI Console. Go to **Networking → Virtual cloud networks →** your VCN **→ Security Lists →** the subnet's security list (usually *Default Security List*), and click **Add Ingress Rules**. Add a rule with source CIDR `0.0.0.0/0`, IP protocol *TCP* and destination port `80`, and another one for `443`. If the instance uses a Network Security Group, add the rules there instead.

#### Configure
Copy `cert.conf.example` to `cert.conf`, and edit `cert.conf` to set `DOMAIN` and `EMAIL`:
```bash
cp cert.conf.example cert.conf
nano cert.conf
```

#### Install
```bash
sudo ./cert.sh install
sudo systemctl daemon-reload
sudo systemctl restart pypam
```
This installs nginx and certbot, gets the certificate, configures nginx and automatic renewal, and checks the result.

To reinstall, or after changing `cert.conf`, run `sudo ./cert.sh install --force`.

#### Commands
| Command | What it does |
| :--- | :--- |
| `sudo ./cert.sh install` | Sets up HTTPS. Add `--force` to reinstall. |
| `sudo ./cert.sh renew` | Renews the certificate if it expires in less than 30 days. Add `--force` to renew anyway, or `--dry-run` to only test. |
| `sudo ./cert.sh check` | Checks the certificate the server is using. Add `--min-days 30` to fail if it expires in less than 30 days (default: 14). |
| `./cert.sh help` | Shows all commands. `./cert.sh help <command>` shows the options of one command. |

#### Renewal
Renewal is automatic: certbot checks twice a day and renews the certificate when it has less than 30 days left. To check that it works:
```bash
sudo ./cert.sh check            # certificate in use, expiry date and renewal schedule
sudo ./cert.sh renew --dry-run  # tests a renewal
```

Let's Encrypt no longer sends expiry e-mails. To be warned in the system log, add a weekly check in `/etc/cron.d/pypam-check-cert`:
```
0 8 * * 1 root <APP_DIR>/cert.sh check > /dev/null || logger -t pypam "TLS certificate check FAILED"
```
Replace `<APP_DIR>` with the directory where PyPAM is installed.

---

## 🔄 Updating PyPAM

To update a running instance to the latest version:

```bash
# in the account of PyPAM
cd pypam
git pull
make setup
make image        # only if something in sandbox/ changed
# from an account with sudo
sudo systemctl restart pypam
```

---

## 🎓 New Term: Updating the Student Roster

At the start of each new term, replace the live student list with the new cohort. Last term's students will lose access; the new cohort will be able to log in immediately — **no service restart needed** (PyPAM re-reads `students.txt` on every login).

### 1. Obtain the new term's roster
Save the roster from SIGAA as `students_table.txt` in your local clone, with the student ID in the **2nd column** (existing convention).

### 2. Regenerate `students.txt` locally
```bash
cat students_table.txt | python3 create_student_passwords.py | .venv/bin/python hash_passwords.py > students.txt
```

### 3. Transfer the file to the live server
```bash
scp students.txt username@<HOST>:/tmp/students.txt.new
```

### 4. Back up and atomically swap on the live server
```bash
ssh username@<HOST>
cd /home/pypam/pypam
sudo cp -p students.txt students.txt.bak.$(date +%Y%m%d-%H%M%S)
sudo install -o pypam -g pypam -m 600 /tmp/students.txt.new students.txt.new
sudo mv students.txt.new students.txt
rm /tmp/students.txt.new
sudo wc -l students.txt   # should match the local file's line count
```

The backup (`students.txt.bak.YYYYMMDD-HHMMSS`) is your rollback if anything looks wrong — `mv students.txt.bak.<timestamp> students.txt` restores it.

### 5. Verify
Log in to PyPAM as one of the newly enrolled student IDs (password = ID reversed) to confirm the swap took effect.

### Adding only a few students
If you just need to add one or two students mid-term (rather than rolling over the whole cohort), log in to the admin portal at `/admin` and use the **"+ NOVO"** button — it writes to the same `students.txt` file.

---

## 🛠️ Management Commands

| Action | Command |
| :--- | :--- |
| **Check Health** | `sudo systemctl status pypam` |
| **View Live Logs** | `sudo journalctl -u pypam -f` |
| **Restart App** | `sudo systemctl restart pypam` |
| **Stop App** | `sudo systemctl stop pypam` |
| **View Crash Logs** | `sudo journalctl -u pypam --since "1 hour ago"` |
| **Check Certificate** | `sudo ./cert.sh check` |
| **List Certificates** | `sudo certbot certificates` |
| **Renewal Timer** | `systemctl list-timers 'certbot*'` |
| **Test Renewal** | `sudo ./cert.sh renew --dry-run` |
| **Renew Now** | `sudo ./cert.sh renew --force` |

---

## 🔒 Security Features
- **HTTPS**: TLS encryption via nginx + Let's Encrypt with automatic certificate renewal.
- **Secure Cookies**: Session cookies are marked `https_only` when `HTTPS_ENABLED=true`.
- **Rootless Podman**: PyPAM refuses to start with a Podman that has root. Its socket is never given to a container.
- **Never root inside**: programs run as `nobody`, without capabilities, and cannot gain privileges. Outside, that user has no access to the files of PyPAM.
- **No network, read-only system**: programs write only in temporary folders, limited in size, where nothing can be executed.
- **Limits** of memory, CPU, processes and time for each container.
- **Two checks of forbidden operations**: in the text of the program (`pypam/safety.py`) and while it runs (`sandbox/guard.py`). They give clear messages, and the container holds what gets past them.
- **What containers send is not trusted**: PyPAM limits it, checks it and gives it only to the student who ran the program.
- No sandbox is perfect: keep the system updated.

---

## 🧪 Testing

The tests use real containers, but not the real credential files. They cover login, programs, pictures, files, the step-by-step view and each layer of security. `tests/test_text_io.py` runs text programs with plain Python and with PyPAM, and both must give the same result.

```bash
make test
.venv/bin/pytest tests/test_security.py   # only one part
```

## 🙏 Credits

[CodeMirror](https://codemirror.net) (MIT) is the editor. The step-by-step view comes from python-program-visualizer (MIT), which gives its own credits.
