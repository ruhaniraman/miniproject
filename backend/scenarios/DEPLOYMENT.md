# How would you deploy this?

**Short answer:** keep everything that must be fast at the ground, and put everything that must be shared in the cloud.

```
 At each ground                                      Cloud
 sensor --UDP--> small computer --HTTPS, results--> API --> database
                 (model, live session, scoring) <--scenarios-- file storage + CDN
                        |
                        +--WebSocket--> screen at the ground
```

**Today (demo):** one laptop does it all over a phone hotspot: it receives the sensor data, runs the model, scores the attempt and saves to SQLite. It needs no internet once set up.

**With many grounds:**

| Part | Where | Why |
|---|---|---|
| Sensor data, model, live session | Small computer at the ground | UDP has no delivery guarantee, so keep it on local Wi-Fi. No internet delay, and play continues if the connection drops. |
| Scores and leaderboard | Cloud API + PostgreSQL | SQLite suits one machine; many grounds writing at once need a database server. |
| Scenario files | File storage + CDN | They are built once and never change during play, so they are cheap to copy everywhere. |
| Model updates | Versioned file each ground downloads | We can roll back if a new model is worse. |

## Likely follow-up questions

**Why not send raw sensor data to the cloud?** Each sensor makes 500 readings a second. The cloud only needs the final result, which is a few hundred bytes per attempt.

**What if the internet drops?** The ground saves results locally and sends them when it reconnects. Each attempt has a unique ID, so a resend is not counted twice.

**How does it scale?** Each new ground brings its own computer, so live processing grows with it. The cloud only handles a small request per attempt.

**What about security?** The demo has no login because it runs on a private hotspot. A real version needs HTTPS, a key per ground, and authenticated sensor packets, because plain UDP can be faked.

**What is built now?** Only the single-laptop version. The rest of this page is the plan.
