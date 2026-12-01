# Playbooks

A collection of Ansible Playbooks

```
ssh-copy-id -i ~/.ssh/id_<NAME> <USER>@<HOST>
pipenv run home
pipenv run controller
```

## Edge services

Set `services` on each host in `hosts.ini`. Include `gatus` to run Gatus
and add that host to the Docker group so a full playbook run installs Docker.
An edge host with no `services` entry skips Gatus.

```ini
[edge]
edge-01 services='["gatus"]'
edge-02

[docker]
edge-01
```
