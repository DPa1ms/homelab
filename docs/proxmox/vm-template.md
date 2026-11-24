# VM Template: tmpl-debian

**Status:** Built
**Built in:** Phase 3

## Purpose

Every Debian VM in the homelab is a full clone of one template, `tmpl-debian`. Cloud-init sets the user, SSH key, and network on first boot, and the Ansible `common` role applies the security baseline. A new VM goes from clone to hardened, Docker-ready host with one command.

## Specifications

| Property | Value |
|---|---|
| VMID | 9000 |
| Source image | Debian 13 `genericcloud` (amd64, qcow2) |
| vCPU | 1 |
| RAM | 1 GB |
| Disk | 8 GB on `local-lvm`, `discard` and `ssd` enabled |
| Network | `virtio` on `vmbr0` |
| SCSI controller | VirtIO SCSI single |
| CPU type | Proxmox default (`x86-64-v2-AES`) |
| Console | Serial |
| QEMU guest agent | Enabled in Proxmox; package installed by the `common` role |
| Cloud-init user | `dpa1ms`, SSH key only |
| Cloud-init network | DHCP; static address set per clone |

## Design Choices

| Choice | Reason |
|---|---|
| `genericcloud` image | Identical to `generic` but without drivers for physical hardware, which VMs do not need |
| Cloud image instead of the installer ISO | No manual installation; cloud-init configures each clone on first boot |
| Default CPU type rather than `host` | Keeps guests able to migrate between cluster nodes with different CPUs |
| Full clones rather than linked clones | Guests do not depend on the template, so it can be rebuilt or deleted safely |
| Hardening in Ansible rather than baked into the image | The baseline lives in version control and can be reapplied to existing guests |
| VMID 9000 | Keeps templates separate from the guest ID range |

## Building the Template

Run on pveLab as the administrative user. Download and verify the image:

```bash
cd /tmp
wget https://cloud.debian.org/images/cloud/trixie/latest/debian-13-genericcloud-amd64.qcow2
wget https://cloud.debian.org/images/cloud/trixie/latest/SHA512SUMS
sha512sum --ignore-missing -c SHA512SUMS
```

Create the VM and import the disk:

```bash
sudo qm create 9000 --name tmpl-debian --ostype l26 \
  --cores 1 --memory 1024 \
  --net0 virtio,bridge=vmbr0 \
  --scsihw virtio-scsi-single \
  --scsi0 local-lvm:0,import-from=/tmp/debian-13-genericcloud-amd64.qcow2,discard=on,ssd=1 \
  --ide2 local-lvm:cloudinit \
  --boot order=scsi0 \
  --serial0 socket --vga serial0 \
  --agent enabled=1

sudo qm disk resize 9000 scsi0 8G
```

Set the cloud-init defaults, convert to a template, and clean up:

```bash
sudo qm set 9000 --ciuser dpa1ms \
  --sshkeys /home/dpa1ms/.ssh/authorized_keys \
  --ipconfig0 ip=dhcp

sudo qm template 9000
rm /tmp/debian-13-genericcloud-amd64.qcow2 /tmp/SHA512SUMS
```

Cloud-init grants the default user passwordless sudo. This is required for Ansible and is covered in [Baseline Hardening](../security/baseline-hardening.md#accepted-risks).

## Creating a VM from the Template

```bash
sudo qm clone 9000 <vmid> --name <name> --full 1
sudo qm set <vmid> --cores <n> --memory <mb> \
  --ipconfig0 ip=<ip>/16,gw=<gateway-ip> --nameserver <dns-ip> \
  --onboot 1 --startup order=<n>
sudo qm disk resize <vmid> scsi0 <size>G
sudo qm start <vmid>
```

The prefix length must match the LAN (`/16`). Then add the host to the Ansible inventory and apply the baseline:

```bash
cd ansible
ansible-playbook playbooks/site.yml --limit <name>
```

## Verification

After cloning, confirm cloud-init finished and DNS was configured:

```bash
cloud-init status --long        # status: done
cat /etc/resolv.conf            # lists the nameserver set on the clone
ip -br addr                     # address shows the /16 prefix
```

Debian 13 ships a newer cloud-init than earlier releases, and some users have reported nameservers not being applied on Proxmox. This was checked on the first test clone and the nameserver was set correctly.

## Updating the Template

The template is not patched in place. To pick up a newer Debian point release, rebuild it from a fresh image using the steps above. Existing guests are unaffected because they are full clones, and Ansible plus unattended upgrades keep them current.
