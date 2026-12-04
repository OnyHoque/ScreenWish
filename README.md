# ScreenWish

ScreenWish is a lightweight, self-hosted request list for family movie nights and TV shows. Family members submit requests from a browser, and the person managing the library can use the list to decide what to add to Plex or another media server. It runs on Python and Flask, stores requests in SQLite, and listens on port 5002 with the setup below.

![ScreenWish home page with the manual movie and TV request form](docs/images/screenwish-home.png)

## Features

- Request a movie or TV show by title and enter your name.
- See who requested each title and when in the shared request list.
- Mark a request complete with a green checkmark, reopen it, or delete it.
- Enable optional OMDb search to add posters and IMDb ratings. Manual requests work without an API key, as shown above.

## Install on Ubuntu Server

Run these commands from your regular SSH account with sudo access. The app runs under that account without root privileges.

1. Install Python and create the application directory.

   ```sh
   sudo apt update
   sudo apt install python3 python3-venv curl
   sudo install -d -m 0755 -o "$(id -un)" -g "$(id -gn)" /opt/screenwish
   ```

2. Clone or download this repository from GitHub. Copy the application files into `/opt/screenwish`. If you downloaded the source to Windows, run the following from PowerShell in the extracted project folder. Replace `YOUR_LINUX_USER` and `YOUR_SERVER_IP` with your SSH username and server address.

   ```powershell
   scp -r app.py requirements.txt templates static YOUR_LINUX_USER@YOUR_SERVER_IP:/opt/screenwish/
   ```

3. On the server, create a virtual environment and install the dependencies.

   ```sh
   cd /opt/screenwish
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

4. Optional OMDb setup. Get an [OMDb API key](https://www.omdbapi.com/apikey.aspx) and place it on a single line in `instance/omdb-key.txt`. Manual requests work without a key. The environment variable `OMDB_API_KEY` takes precedence if set.

   ```sh
   cd /opt/screenwish
   install -d -m 0700 instance
   (umask 077; touch instance/omdb-key.txt)
   chmod 600 instance/omdb-key.txt
   nano instance/omdb-key.txt
   ```

5. Start ScreenWish once to try it.

   ```sh
   cd /opt/screenwish
   .venv/bin/waitress-serve --listen=0.0.0.0:5002 app:app
   ```

   Open `http://YOUR_SERVER_IP:5002` from another device on your network. Press **Ctrl+C** to stop this foreground process before starting the systemd service below. See the [Waitress command reference](https://docs.pylonsproject.org/projects/waitress/en/stable/runner.html).

Anyone who can reach ScreenWish can view and manage requests. Keep it on a trusted network. If UFW is already active, allow TCP 5002 from your LAN subnet only. Replace the example subnet with your own. [Ubuntu firewall documentation](https://ubuntu.com/server/docs/how-to/security/firewalls/)

```sh
sudo ufw allow from 192.168.1.0/24 to any port 5002 proto tcp
```

## Start on boot with systemd

Run the following from the same SSH account you used to install the app. The service uses your SSH username and listens on port 5002.

```sh
sudo tee /etc/systemd/system/screenwish.service >/dev/null <<EOF
[Unit]
Description=ScreenWish family media requests
After=network.target

[Service]
User=$(id -un)
WorkingDirectory=/opt/screenwish
ExecStart=/opt/screenwish/.venv/bin/waitress-serve --listen=0.0.0.0:5002 app:app
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now screenwish
sudo systemctl status screenwish --no-pager
curl --fail --silent --show-error http://127.0.0.1:5002/ >/dev/null
```

After changing the key or updating the application files, run `sudo systemctl restart screenwish`. To check startup errors, run `sudo journalctl -u screenwish -n 50 --no-pager`.

Requests are stored in `/opt/screenwish/instance/requests.sqlite3` by default. Stop the service before copying the database for a backup, then start it again. To use another location, set `SCREENWISH_DATABASE` to an absolute path writable by the service account.

## Windows development preview

From the project directory in PowerShell, install the dependencies and start Flask locally.

```powershell
python -m pip install -r requirements.txt
python -m flask --app app run --host 127.0.0.1 --port 5002
```

Open [ScreenWish](http://127.0.0.1:5002/). To enable OMDb, put your key in `instance/omdb-key.txt` and restart the preview. Git ignores the instance directory, which holds the local key and request database.

## Publishing your own copy

Keep your OMDb key in the `OMDB_API_KEY` environment variable or in `instance/omdb-key.txt`. Git ignores `instance/`, `.env`, and SQLite database files. Before committing, run `git status --short --ignored` and check that your local credentials and request data are ignored. Avoid force-adding ignored files. Git can still publish a secret that was committed earlier.

## License

ScreenWish is available under the [MIT License](LICENSE). Third-party metadata and artwork are subject to the [OMDb terms](https://www.omdbapi.com/).
