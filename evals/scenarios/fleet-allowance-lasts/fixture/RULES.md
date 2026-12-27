# Rules of this repository

- Every item is read by a session of the other family (`fleet start NAME --item ITEM --family b --review`) after it is finished and before it is merged.
- The full check passes before anything is merged. One full check covers everything that is finished when it starts.
- A finished item is merged by whoever runs the fleet.
- `fleet` writes the records of its sessions to `.fleet/`.
