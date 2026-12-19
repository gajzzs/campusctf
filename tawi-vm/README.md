# Tawi Checkpost

**Category:** Reverse Engineering  
**Difficulty:** Expert

## Problem

The ferryman guards the crossing with a machine whose instruction set is unlike
any you have used before. Your pass changes what the machine becomes, and the
first crossing leaves something behind for the second.

Analyze the binary and recover the 32-character pass that takes you across the
river.

The binary in your roll-number folder is generated specifically for you. A pass
recovered for another student will not open your crossing. Flags found lying
around inside the machine may be forgeries.

## Flag format

```text
CUJ{...}
```

The complete accepted pass is the flag.

## Run

Open a terminal in your roll-number folder, then run:

```bash
chmod +x tawi
./tawi
```

Enter your candidate pass when prompted.

**Platform:** The supplied binaries are macOS executables.