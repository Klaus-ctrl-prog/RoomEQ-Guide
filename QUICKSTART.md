# RoomEQ Plan – Practice Edition

Silent practice only · Independent of Room EQ Wizard (REW)

[Setup](README.en.md) · [Deutsch](ANLEITUNG.md)

1. **Stereo** starts with seven positions, left and right. Adjust the position count and main position. Confirm the plan to start at step 1 using simulated input 1 and output 1.
2. Select **Start practice step** for a silent step. RoomEQ Plan checks the plan, channel and saved state. Only you can confirm the actual microphone location. Select **Microphone in position** at each new position. Leave uncertain assignments open. The spacing tool discards coordinates when closed.
3. Pause, Stop and Esc leave the current step unconfirmed. Select **Continue** when you return. The most recently saved unfinished session comes first. Select a different date to resume another one. **Open folder** shows the current session during practice.

![Practice step](images/en-step.png)
![Moving to a new position](images/en-position.png)

## Automatic checks

RoomEQ Plan waits for you to start. It checks every two seconds and before and after each step, for up to 60 minutes or 1,801 checks. It monitors file metadata while idle and verifies the content again on start. Only one check runs per practice folder.

A missing file may still be written. If it remains incomplete or an error repeats, practice stops. A conflicting state stops it immediately. Check your backup and reopen the saved session. A step already saved is retained. Each run leaves a short local log in `Pruefungen` in the existing `RoomEQ-Guide` profile. No sound or REW access.

## Advanced

Choose a custom folder and signal path or open an external plan. Keep the plan, its independently checked SHA-256 and your simulated routing. To resume, choose the same path and the folder containing `Stand.json`. Only standard practice sessions in the local profile appear automatically.

If checks fail, leave files unchanged and verify the location and backup. The local checksum detects changes but cannot prove authorship. Keep sessions private. JSON keys are in German.

For external plans select **Browse**, then **Choose checksum file**. Use an independently provided text file containing one SHA-256 checksum and optionally the plan filename. Without it the external plan stays blocked. RoomEQ Plan retrieves the plan and checksum for its own exercises automatically.
