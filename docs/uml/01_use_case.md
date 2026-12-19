# Use-case diagram

Mermaid has no native use-case notation, so actors are drawn as stadium nodes and
use cases as rounded nodes inside the system boundary.

```mermaid
flowchart LR
    analyst([Race fan / Analyst])
    mlEng([ML developer])
    fastf1[(FastF1 timing archive)]

    subgraph system["ApexStrategy AI (system boundary)"]
        uc1(View data & model status)
        uc2(Browse seasons / events / sessions / drivers)
        uc3(Inspect lap history & tyre stints)
        uc11(Compare 2–4 drivers in a session)
        uc12(Expand dataset 2020–2026 & retrain)
        uc4(Predict a lap time)
        uc5(Compare one-stop vs two-stop plans)
        uc6(Save strategy run)
        uc7(Reopen / export saved run)
        uc8(View model metrics & plots)
        uc9(Download & prepare race data)
        uc10(Train & evaluate model)
    end

    analyst --- uc1
    analyst --- uc2
    analyst --- uc3
    analyst --- uc11
    analyst --- uc4
    analyst --- uc5
    analyst --- uc6
    analyst --- uc7
    analyst --- uc8
    mlEng --- uc9
    mlEng --- uc10
    uc9 --- fastf1
    mlEng --- uc12
    uc12 --- fastf1
    uc5 -. includes .-> uc4
    uc6 -. extends .-> uc5
```
