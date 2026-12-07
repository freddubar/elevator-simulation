# Fixed assignment; a left-behind passenger calls again

A call is assigned to one elevator and never moved to another, even when a better elevator appears later. If that elevator reaches the passenger full (it stops or passes by), the passenger is left behind and immediately makes a new call, which is assigned like any other. This mirrors real destination dispatch, where the screen tells a person "take elevator C" and changing it would strand people walking to the wrong door. We rejected reassignment before pickup (lower waits, but unrealistic) and planning assignments so nobody is ever left behind (too much route-planning for a 4–6 hour budget).

## Consequences

- Wait and total time run from the passenger's first call, so being left behind shows up in the stats instead of being hidden by a fresh clock (assumptions B8).
- Waiting passengers board in order of first call, and an idle elevator heads toward whoever has waited longest (B9, C6). Together these mean a passenger who keeps being left behind moves to the front, so nobody waits forever (brief objective 1).

See assumptions B1, B3, B7–B10, C6.
