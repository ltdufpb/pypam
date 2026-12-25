# Installing PyPAM 2 on Debian 13

For someone with the `root` account of a new server. Run all the commands as `root`, in this order.

**PyPAM 2 runs no program on the server.** The programs of the students run in their own browsers, and the server only delivers files. So there is no database, no login, no container and no PyPAM service: only nginx.

## How it is isolated

| | |
| :--- | :--- |
| Account `pypam2` | Downloads and builds the site. It has no password, cannot log in, and has no privileges |
| `root` | Only copies the finished files. Nothing that was downloaded by the build runs as `root` |
| `/var/www/pypam2` | Belongs to `root`. nginx reads it, and cannot change it |
| nginx | Answers requests as `www-data`. systemd keeps it from writing outside its logs and temporary files, from seeing `/home` and `/root`, and from gaining privileges |
| Firewall | Only SSH, 80 and 443 are open |

For the strongest isolation, use a virtual machine only for PyPAM 2. Do not install it on the server of PyPAM 1.

## Before you start

- A server with Debian 13, 1 GB of memory and 2 GB of free disk.
- A domain, such as `pypam2.example.com`, that already points to the server.
- Ports 80 and 443 open also in the provider's own firewall, if it has one. Port 80 must stay open: the certificate is renewed through it.

HTTPS is not optional. Without it, browsers allow neither the shared memory that Python needs nor the use without internet.

## 1. Packages

```bash
apt update && apt full-upgrade -y
apt install -y git python3 rsync nginx certbot ufw logrotate unattended-upgrades
```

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
useradd --system --user-group --home-dir /var/lib/pypam2 --shell /usr/sbin/nologin pypam2
install -d -o pypam2 -g pypam2 -m 700 /var/lib/pypam2

git clone --branch pypam2 https://github.com/ltdufpb/pypam.git /opt/pypam2
git clone https://github.com/ltdufpb/python-program-visualizer.git /opt/python-program-visualizer
```

The code in `/opt` belongs to `root`. The account `pypam2` works on a copy.

## 4. Build and publish

```bash
/opt/pypam2/publish.sh
```

It downloads about 80 MB the first time, and checks the SHA-256 of each file. It ends with `Published in /var/www/pypam2`.

## 5. Confine nginx

```bash
rm -f /etc/nginx/sites-enabled/default
install -D -m 644 /opt/pypam2/nginx/hardening.conf /etc/systemd/system/nginx.service.d/pypam2.conf
systemctl daemon-reload
systemctl restart nginx
```

## 6. HTTPS

Write your domain and e-mail in `cert.conf`, in place of the examples:

```bash
cd /opt/pypam2
cp cert.conf.example cert.conf
nano cert.conf
./cert.sh install
```

This gets a free certificate from Let's Encrypt, puts the site in nginx, and sets up automatic renewal.

## 7. Check

```bash
/opt/pypam2/cert.sh check
systemctl is-active nginx
systemd-analyze security nginx --no-pager | tail -1
ufw status
```

The certificate must have no `FAIL` line, and nginx must be `active`. In `systemd-analyze`, smaller is better; with step 5, nginx gets about 2.6.

Then open `https://<your domain>` in a browser and run:

```python
name = input("Name? ")
print("Hello,", name)
```

Try it on a phone too.

## Updating PyPAM 2

```bash
git -C /opt/pypam2 pull
git -C /opt/python-program-visualizer pull
/opt/pypam2/publish.sh
install -m 644 /opt/pypam2/nginx/pypam2.conf /etc/nginx/sites-available/pypam2
nginx -t && systemctl reload nginx
```

Students receive the new version the next time they open PyPAM 2 with internet, and it starts working at the opening after that.

There is nothing to back up: the files of the students are only on their own devices, and everything else can be installed again.

## If something goes wrong

| Problem | What to see |
| :--- | :--- |
| `cert.sh install` does not get the certificate | The domain must point to this server, and port 80 must be reachable from outside |
| nginx does not start | `nginx -t` and `journalctl -u nginx -n 30` |
| To find out whether the confinement is the cause | `rm /etc/systemd/system/nginx.service.d/pypam2.conf`, then `systemctl daemon-reload` and `systemctl restart nginx`. Repeat step 5 afterwards |
| The page opens, but says that the browser cannot run PyPAM 2 | It was opened without HTTPS, or the browser is too old |
| Error pages (404) | `/var/log/nginx/error.log`, and run `publish.sh` again |

## Removing

```bash
rm -f /etc/nginx/sites-enabled/pypam2 /etc/nginx/sites-available/pypam2 /etc/systemd/system/nginx.service.d/pypam2.conf
systemctl daemon-reload && systemctl restart nginx
certbot delete --cert-name pypam2
rm -rf /var/www/pypam2 /opt/pypam2 /opt/python-program-visualizer
userdel --remove pypam2
```

Browsers that already opened PyPAM 2 keep their copy, which goes on working without the server.
