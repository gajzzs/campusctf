# Campus Wallet

**Category:** Web Security  
**Difficulty:** Expert

## Problem

The university canteen has gone cashless. Every student receives **Rs 100 in
play-credits**, but the **Golden Thali costs Rs 1000**. Its receipt carries a
special note—and special thalis cannot be ordered without the canteen manager's
fresh countersign.

Register using your own roll number, explore the canteen service, and find a
way to obtain the Golden Thali's genuine receipt.

The posted policies may not tell the whole story. Some receipts and flags
found around the service are deliberate forgeries.

## Flag format

```text
CUJ{...}
```

The flag is unique to your registered roll number.

## Play

Open the challenge URL provided by the organizer:

```text
http://<host>:5000/
```

The page at `/` is the only in-game documentation. This challenge uses only
sandboxed canteen play-credits; no real money or payment system is involved.