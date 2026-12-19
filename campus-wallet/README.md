# Campus Wallet

**Category:** Web Security  
**Difficulty:** Expert

## Problem

The university canteen has gone cashless. Every student receives **Rs 100 in
play-credits**, but the **Golden Thali costs Rs 1000**. Its receipt carries a
special note — and special thalis require both the manager's fresh countersign
**and** the chef's word of the day.

The registrar has sealed your roll number and pinned it to the canteen
notice board. Unseal it with the canteen's motto, register with the roll you
recover, and find a way to obtain the Golden Thali's genuine receipt.

The posted policies may not tell the whole story. The canteen is more than
one counter — look around campus. Some receipts and flags found around the
service are deliberate forgeries.

## Flag format

```text
CUJ{...}
```

The flag is unique to your registered roll number.

## Play

Open the challenge URL provided by the organizer:

```text
https://campus-wallet-mqwr.onrender.com/
```

The page at `/` is the in-game documentation. This challenge uses only
sandboxed canteen play-credits; no real money or payment system is involved.
