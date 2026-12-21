#!/bin/bash
cat > /usr/local/bin/cloudsaver-idle-stop.sh <<'EOF'
#!/bin/bash
# Stops this machine when nobody is logged in.
GRACE_MINUTES=3        # minutes with nobody logged in, after someone has logged in
FIRST_LOGIN_WAIT=10    # minutes to wait for the first login after the machine starts
idle=0
seen=0
while true; do
  sleep 60
  users=$(who | wc -l)
  if [ "$users" -gt 0 ]; then
    seen=1; idle=0
  else
    idle=$((idle+1))
  fi
  limit=$FIRST_LOGIN_WAIT
  [ "$seen" -eq 1 ] && limit=$GRACE_MINUTES
  if [ "$idle" -ge "$limit" ]; then
    logger "cloudsaver: no logins for $idle minutes, stopping machine"
    systemctl poweroff
    exit 0
  fi
done
EOF
chmod +x /usr/local/bin/cloudsaver-idle-stop.sh
cat > /etc/systemd/system/cloudsaver-idle-stop.service <<'EOF'
[Unit]
Description=CloudSaver idle stop
After=network.target
[Service]
ExecStart=/usr/local/bin/cloudsaver-idle-stop.sh
Restart=on-failure
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now cloudsaver-idle-stop.service
