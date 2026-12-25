# Installing PyPAM 2 on Debian 13

For someone with the `root` account of a new server. Run all the commands as `root`, in this order.

**No program of a student runs on the server.** They run in the browsers of the students, and the server only delivers files. So there is no database, login or container: only one service, `pypam2`, which is nginx with the site.

## Who does what

| | |
| :--- | :--- |
| Account `pypam2` | Runs the service, and downloads and builds the site. It has no password and cannot log in |
| Service `pypam2` | No process is `root`. Its only privilege is to use the ports 80 and 443. It writes only in `/run/pypam2`, does not see `/home`, cannot run other programs, and cannot start connections to other places |
| `root` | Installs, copies the finished files, and renews the certificate with Debian's certbot. Nothing that the build downloaded runs as `root` |

| Folder | Belongs to | |
| :--- | :--- | :--- |
| `/home/pypam2/pypam` | `root` | the code |
| `/home/pypam2/python-program-visualizer` | `root` | the step-by-step view |
| `/home/pypam2/build` | `pypam2` | a copy of both, where the site is built |
| `/var/www/pypam2` | `root` | the finished site, which the service only reads |
| `/etc/pypam2` | `root` | configuration and certificate |

The code belongs to `root` because `root` runs `publish.sh`. The account `pypam2` can change neither the code nor the site.

For the strongest isolation, use a virtual machine only for PyPAM 2. Do not install it on the server of PyPAM 1.

## Before you start

- A server with Debian 13, 1 GB of memory and 2 GB of free disk. It must be a physical or virtual machine. In a container (LXC, Docker), the confinement may not work.
- A domain, such as `pypam2.example.com`, that already points to the server.
- Ports 80 and 443 open also in the provider's own firewall, if it has one. Port 80 must stay open: the certificate is renewed through it.

HTTPS is not optional. Without it, browsers allow neither the shared memory that Python needs nor the use without internet.

## 1. Packages

```bash
apt update && apt full-upgrade -y
apt install -y git python3 rsync openssl nginx certbot ufw unattended-upgrades
systemctl disable --now nginx
systemctl mask nginx
```

Debian's own nginx service stays off, because it starts as `root`. PyPAM 2 uses the same program in its own service.

Security updates of Debian, by themselves:

```bash
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
```

## 2. Firewall

> If your SSH uses another port, write it in place of `22`. Otherwise you will lose access to the server.

```bash
ufw allow 22/tcp
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
```

## 3. Account and code

```bash
useradd --system --user-group --no-create-home --home-dir /home/pypam2 --shell /usr/sbin/nologin pypam2
install -d -o root -g pypam2 -m 750 /home/pypam2
install -d -o pypam2 -g pypam2 -m 700 /home/pypam2/build
cd /home/pypam2
git clone --branch pypam2 https://github.com/ltdufpb/pypam.git
git clone https://github.com/ltdufpb/python-program-visualizer.git
```

## 4. Build and publish

```bash
/home/pypam2/pypam/publish.sh
```

The first time, it downloads about 80 MB, and checks the SHA-256 of each file. It ends with `Published. PyPAM 2 is active.`

## 5. HTTPS

Until now the service uses a temporary certificate, which browsers refuse. Write your domain and e-mail here, and get the real one from Let's Encrypt, which is free:

```bash
DOMAIN=pypam2.example.com
EMAIL=you@example.com
certbot certonly --webroot -w /var/www/certbot --cert-name pypam2 -d "$DOMAIN" -m "$EMAIL" \
    --agree-tos --no-eff-email --non-interactive --deploy-hook "/home/pypam2/pypam/publish.sh certificate"
```

Debian renews it by itself, and `publish.sh certificate` gives each new one to the service. To test the renewal:

```bash
certbot renew --dry-run
```

## 6. Check

```bash
ps -o user,args -C nginx                                # only pypam2, never root
systemd-analyze security pypam2 --no-pager | tail -1    # smaller is better
systemctl list-timers certbot.timer --no-pager
ufw status
```

Then open `https://<your domain>` in a browser and run:

```python
name = input("Name? ")
print("Hello,", name)
```

Try it on a phone too.

## Updating PyPAM 2

```bash
git -C /home/pypam2/pypam pull
git -C /home/pypam2/python-program-visualizer pull
/home/pypam2/pypam/publish.sh
```

Students receive the new version the next time they open PyPAM 2 with internet, and it starts working at the opening after that.

There is nothing to back up: the files of the students are only on their own devices, and everything else can be installed again.

## If something goes wrong

| Problem | What to see |
| :--- | :--- |
| The service does not start | `journalctl -u pypam2 -n 30` |
| certbot does not get the certificate | The domain must point to this server, and port 80 must be reachable from outside |
| The browser says that the certificate is not valid | Step 5 was not finished |
| The page says that the browser cannot run PyPAM 2 | The browser is too old |
| A file is missing (404) | `journalctl -u pypam2 -n 30`, and run `publish.sh` again |

The service keeps no record of who visits it. Errors go to the system's journal, and may include the address of the visitor.

## Removing

```bash
systemctl disable --now pypam2
certbot delete --cert-name pypam2 --non-interactive
rm -rf /etc/systemd/system/pypam2.service /etc/pypam2 /var/www/pypam2 /home/pypam2
systemctl daemon-reload
userdel pypam2
```

Browsers that already opened PyPAM 2 keep their copy, which goes on working without the server.
