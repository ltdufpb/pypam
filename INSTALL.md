# Installing PyPAM 2 on Debian 13

For someone with an account that can use `sudo`, on the server. Run the commands in this order, from that account.

**No program of a student runs on the server.** They run in the browsers of the students, and the server only delivers files. So there is no database, login or container: only one service, `pypam2`, which is a small nginx of its own.

The machine can have other services. PyPAM 2 opens no port: the nginx of the machine receives the visits, together with those of the other sites, and passes them on. It needs its own domain or subdomain, not a folder of another site.

## Who does what

| | |
| :--- | :--- |
| Account `pypam2` | Runs the service, and downloads and builds the site. It has no password and cannot log in |
| Service `pypam2` | No process is `root`, and none has any privilege or network. It answers only in the socket `/run/pypam2/http.sock`, writes only in `/run/pypam2`, does not see `/home`, and cannot run other programs |
| nginx of the machine | Receives the visits in the ports 80 and 443, and keeps the certificate. It is the normal one of Debian, shared with the other sites |
| `root`, through `sudo` | Installs, copies the finished files, and renews the certificate with Debian's certbot. Nothing that the build downloaded runs as `root` |

| Folder | Belongs to | |
| :--- | :--- | :--- |
| `/home/pypam2/pypam` | `root` | the code |
| `/home/pypam2/python-program-visualizer` | `root` | the step-by-step view |
| `/home/pypam2/build` | `pypam2` | a copy of both, where the site is built |
| `/var/www/pypam2` | `root` | the finished site, which the service only reads |
| `/etc/pypam2` | `root` | configuration |

The code belongs to `root` because `root` runs `publish.sh`. The account `pypam2` can change neither the code nor the site.

A virtual machine only for PyPAM 2 is still the strongest isolation. Do not install it on the server of PyPAM 1.

## Before you start

- A server with Debian 13, with 1 GB of free memory and 2 GB of free disk. A VPS works.
- Your account in the group `sudo`: `sudo -v` must give no error.
- A domain, such as `pypam2.example.com`, that already points to the server.
- Ports 80 and 443 open also in the provider's own firewall, if it has one. Port 80 must stay open: the certificate is renewed through it.

HTTPS is not optional. Without it, browsers allow neither the shared memory that Python needs nor the use without internet.

## 1. See what is already running

```bash
sudo ss -tlnp '( sport = :80 or sport = :443 )'    # who receives the visits
ls /etc/nginx/sites-enabled/                       # sites in nginx
sudo certbot certificates                          # certificates
```

The last two may not exist yet, and that is fine. Existing sites and certificates are not changed: PyPAM 2 gets its own certificate, with the name `pypam2`. About the first command:

- **Nothing, or `nginx`**: continue.
- **Another program**, such as `apache2`, `caddy` or `docker-proxy`: read [With another web server](#with-another-web-server) first.

## 2. Packages and firewall

```bash
sudo apt update
sudo apt install -y git python3 rsync nginx certbot python3-certbot-nginx
sudo ufw status
```

Only if the last command answers `Status: active`, open the two ports:

```bash
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
```

If it answers something else, or `command not found`, go on. If there is no active firewall, do not turn one on without first allowing SSH and the ports of all the other services. PyPAM 2 does not depend on it.

## 3. Account and code

```bash
sudo useradd --system --user-group --no-create-home --home-dir /home/pypam2 --shell /usr/sbin/nologin pypam2
sudo install -d -o root -g pypam2 -m 750 /home/pypam2
sudo install -d -o pypam2 -g pypam2 -m 700 /home/pypam2/build
sudo git -C /home/pypam2 clone --branch pypam2 https://github.com/ltdufpb/pypam.git
sudo git -C /home/pypam2 clone https://github.com/ltdufpb/python-program-visualizer.git
```

Your own account cannot open `/home/pypam2` without `sudo`. This is on purpose.

## 4. Build and publish

```bash
sudo /home/pypam2/pypam/publish.sh
```

The first time, it downloads about 80 MB, and checks the SHA-256 of each file. It ends with `Published. PyPAM 2 is active.`

## 5. Address and HTTPS

Write your domain and e-mail in the first two lines:

```bash
DOMAIN=pypam2.example.com
EMAIL=you@example.com
sudo sed "s/DOMAIN/$DOMAIN/" /home/pypam2/pypam/nginx/site.conf | sudo tee /etc/nginx/sites-available/pypam2 > /dev/null
sudo ln -s /etc/nginx/sites-available/pypam2 /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx --cert-name pypam2 -d "$DOMAIN" -m "$EMAIL" --agree-tos --no-eff-email --redirect --non-interactive
```

certbot gets a free certificate from Let's Encrypt and changes only the file `sites-available/pypam2`. Debian renews it by itself. To make sure of that, and to test the renewal:

```bash
sudo systemctl enable --now certbot.timer
sudo certbot renew --cert-name pypam2 --dry-run
```

## 6. Check

```bash
ps -u pypam2 -o user,args                               # the service, all as pypam2
systemd-analyze security pypam2 --no-pager | tail -1    # smaller is better
systemctl list-timers certbot.timer --no-pager          # must show the next renewal
```

Then open `https://<your domain>` in a browser and run:

```python
name = input("Name? ")
print("Hello,", name)
```

Try it on a phone too.

## Updating PyPAM 2

```bash
sudo git -C /home/pypam2/pypam pull
sudo git -C /home/pypam2/python-program-visualizer pull
sudo /home/pypam2/pypam/publish.sh
```

This does not touch the nginx of the machine nor the other sites.

Students receive the new version the next time they open PyPAM 2 with internet, and it starts working at the opening after that.

There is nothing to back up: the files of the students are only on their own devices, and everything else can be installed again.

## If something goes wrong

| Problem | What to see |
| :--- | :--- |
| The service does not start | `sudo journalctl -u pypam2 -n 30` |
| nginx answers "502 Bad Gateway" | The service `pypam2` is stopped: see the line above |
| certbot does not get the certificate | The domain must point to this server, and port 80 must be reachable from outside |
| The browser says that the certificate is not valid | Step 5 was not finished |
| The page says that the browser cannot run PyPAM 2 | The browser is too old |
| A file is missing (404) | `sudo journalctl -u pypam2 -n 30`, and run `sudo /home/pypam2/pypam/publish.sh` again |

The service keeps no record of who visits it. Errors go to the system's journal, and may include the address of the visitor.

## With another web server

If the ports 80 and 443 belong to another program, the service `pypam2` is the same, and that program passes the visits on.

- In step 2, install only `git python3 rsync nginx`. Then turn off the nginx of Debian, which would compete for the ports: `sudo systemctl disable --now nginx`. PyPAM 2 only needs the program.
- Do steps 3 and 4.
- Instead of step 5, create a site with HTTPS for the domain in your web server, which passes everything to the socket `/run/pypam2/http.sock` and **keeps the headers of the answers**. For example, in Caddy: `reverse_proxy unix//run/pypam2/http.sock`; in Apache, with `mod_proxy_http`: `ProxyPass "/" "unix:/run/pypam2/http.sock|http://localhost/"`.

## Removing

This removes only PyPAM 2. nginx and certbot stay, because other sites may use them.


```bash
sudo rm -f /etc/nginx/sites-enabled/pypam2 /etc/nginx/sites-available/pypam2
sudo nginx -t && sudo systemctl reload nginx
sudo certbot delete --cert-name pypam2 --non-interactive
sudo systemctl disable --now pypam2
sudo rm -rf /etc/systemd/system/pypam2.service /etc/pypam2 /var/www/pypam2 /home/pypam2
sudo systemctl daemon-reload
sudo userdel pypam2
```

Browsers that already opened PyPAM 2 keep their copy, which goes on working without the server.
