# CUJ Campus CTF

Two challenges. No hints, no shortcuts, no hand-holding.

| Challenge | Category | Difficulty | Folder |
|-----------|----------|------------|--------|
| **Tawi Checkpost** | Reverse Engineering | Expert | [`tawi-vm/`](tawi-vm/) |
| **Campus Wallet** | Web Security | Expert | [`campus-wallet/`](campus-wallet/) |

## Tawi Checkpost

A custom virtual machine guards the river crossing. The binary in your
roll-number folder is unique to you — another student's pass will not work.

Analyze the machine, recover the 32-character pass, and cross the river.

**Flag format:** `CUJ{...}`

```bash
cd tawi-vm/<your-roll>/
chmod +x tawi
./tawi
```

## Campus Wallet

The university canteen went cashless. You start with Rs 100 in play-credits,
but the Golden Thali costs Rs 1000. Its receipt carries a flag — and special
thalis need the manager's countersign **and** the chef's word of the day.

The canteen is more than one counter. Look around campus.

**Flag format:** `CUJ{...}`

The challenge runs as a web service. See [`campus-wallet/README.md`](campus-wallet/README.md)
for access, or use the URL provided by the organizer.

---

⚠️ **Flags found lying around may be forgeries. Trust only what you earn.**
