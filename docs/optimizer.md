# Could a true optimizer do better?

The reasoning behind the first line of the README's [Next steps](../README.md#7-next-steps): could a scheduler that plans for everyone beat Lowest Added Time, and what do professional systems and research show?


Not for each call, as long as each passenger keeps the elevator shown to them, as the brief requires. When a call comes in, everyone who called before already has their elevator, and elevators sweep (keep going one way while they have stops ahead), so the only choice left is which of the 3 elevators takes the new passenger. Lowest Added Time tries all three, replaying each route, and picks the one that adds the least time for the calls made so far, among those that leave no one already assigned behind ([1.1](../README.md#11-lowest-added-time)). A better choice would need to know calls not yet made, which the brief rules out.

**An example, run in the simulation.** A building of 10 floors with 2 elevators, both idle: E1 at floor 10, where it took an earlier passenger, and E2 at floor 1. Anna calls at floor 5, going to floor 8. One time step later Ben calls at floor 1, also going to floor 8. The 4 plans, each with Anna's total time (wait and ride) plus Ben's:

| Anna rides | Ben rides | Total time, in time steps |
|---|---|---|
| E1 | E1 | 19 + 18 = 37 |
| E1 | E2 | 10 + 9 = 19 |
| E2 | E1 | 9 + 18 = 27 |
| E2 | E2 | 9 + 24 = 33 |

When Anna calls, E2 gets her there in 9 time steps and E1 in 10, so Lowest Added Time gives her E2, and she keeps it. When Ben calls, the best of the 4 plans (19) is gone. Of the 2 left, Lowest Added Time takes the shorter, 27, and so would an optimizer choosing elevators. What it would take to do better here:

- **Knowing at Anna's call that Ben is about to call**: 19. The brief rules out looking ahead.
- **Telling Anna her elevator only when Ben calls**: 20. The brief assigns each call at once.
- **Moving Anna to E1 when Ben calls, or letting E2 turn back for Ben before it picks her up**: both are among the changes to try ([7. Next steps](../README.md#7-next-steps)).

Two calls in the same time step are the one case left. Had Ben called in the same time step as Anna, Lowest Added Time, which places one call at a time, would take 20, and the best plan 19.

What professional systems and research show:

- **TK Elevator's published scheduler uses the same rule, at weight 1**: the new passenger's time to their destination plus the delay to everyone else, and "the elevator with the lowest total cost" gets the call. Once shown, the elevator does not change: "destination control does not allow re-allocation of calls" ([Smith & Peters, 2002](https://download.peters-research.com/library/ETD_Algorithm_with_Destination_Dispatch_and_Booster_Options.pdf)).
- **Researchers have also tried a true optimizer, in a simulation**: each time someone calls, it works out the best plan for everyone waiting, not only the new caller. But everyone already waiting has been told their elevator and keeps it, so in practice it only chooses the new caller's elevator, and waits came out "almost identical" to a rule like Lowest Added Time that places one call at a time. It did better only when the building could tell people their elevator later, just before it arrived, which the brief rules out ([Hiller, Klug & Tuchscherer, 2014](https://opus4.kobv.de/opus4-zib/files/1648/ZR-12-43revisedversion.pdf)).
- **Makers guess the future from the past**: KONE and TK learn each building's daily traffic, for example how many people stand behind one call, and an Otis patent also plans around predicted calls ([US8220591B2](https://patents.google.com/patent/US8220591B2/en)). Call history, a change to try in [7. Next steps](../README.md#7-next-steps), would be this project's version.

So the room left is not in a better choice for each call but in what the brief leaves open: guessing where calls will come from, the order of stops, and rules for the whole flow of people ([7. Next steps](../README.md#7-next-steps)). How far Lowest Added Time is from the best plan for a whole day is not known. Even with every call known in advance, choosing an elevator for each of 300 passengers gives 3^300 possible plans, a number with 144 digits, too many for any computer to try them all; finding the best is a research problem of its own, and no published figure for a group of passenger elevators was found.
