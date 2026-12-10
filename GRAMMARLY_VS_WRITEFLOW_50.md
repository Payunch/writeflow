# WriteFlow vs. Grammarly — 50-Case Side-by-Side Comparison

- **Engine:** Local `coedit_server.py` (`grammarly/coedit-large`, 100% offline) | **Grammarly:** Free Plan (`en-US`, Proofreader)
- **Cases:** 50 | **p50 (median):** `1972.1 ms` | **p95:** `2490.6 ms`

| ID | Category | Input | WriteFlow (`coedit-large`) | Time (ms) | Grammarly (Paste to Compare) |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `nh-001` | clean_control | The library extended its weekend hours during the summer. | The library extended its weekend hours during the summer. | 1998.5 | The library extended its weekend hours during the summer. |
| `nh-002` | clean_control | Our engineering group approved the revised deployment plan. | Our engineering group approved the revised deployment plan. | 1888.0 | Our engineering group approved the revised deployment plan. |
| `nh-003` | clean_control | The invoice includes shipping costs and applicable taxes. | The invoice includes shipping costs and applicable taxes. | 1738.1 | The invoice includes shipping costs and applicable taxes. |
| `nh-004` | clean_control | A technician will replace the router after the site survey. | A technician will replace the router after the site survey. | 2176.9 | A technician will replace the router after the site survey. |
| `nh-005` | clean_control | The gallery opens at ten and closes at six on weekdays. | The gallery opens at ten and closes at six on weekdays. | 2899.7 | The gallery opens at ten and closes at six on weekdays. |
| `nh-006` | clean_control | Several volunteers prepared meals for the neighborhood event. | Several volunteers prepared meals for the neighborhood event. | 1767.5 | Several volunteers prepared meals for the neighborhood event. |
| `nh-007` | clean_control | The application stores each draft locally until synchronization. | The application stores each draft locally until synchronization | 2192.7 | The application stores each draft locally until synchronization. |
| `nh-008` | clean_control | Please send the final agenda to the attendees before noon. | Please send the final agenda to the attendees before noon. | 2045.5 | Please send the final agenda to the attendees before noon. |
| `nh-009` | clean_control | The train reached the station shortly before its scheduled arrival. | The train reached the station shortly before its scheduled arrival time. | 2194.4 | The train reached the station shortly before its scheduled arrival. |
| `nh-010` | clean_control | The research team reviewed the survey responses last week. | The research team reviewed the survey responses last week. | 1878.6 | The research team reviewed the survey responses last week. |
| `nh-011` | grammar | Each contractor have a separate entrance code. | Each contractor will have a separate entrance code. | 1760.5 | Each contractor has a separate entrance code. |
| `nh-012` | grammar | The devices was installed in the west wing. | The devices were installed in the west wing. | 1769.8 | The devices were installed in the west wing. |
| `nh-013` | grammar | She don't remember the exact room number. | She doesn't remember the exact room number. | 1708.7 | She doesn't remember the exact room number. |
| `nh-014` | grammar | He know the route to the distribution center. | He knows the route to the distribution center. | 1739.0 | He knows the route to the distribution center. |
| `nh-015` | grammar | These files is stored in a restricted cabinet. | These files are stored in a restricted cabinet. | 1906.3 | These files are stored in a restricted cabinet. |
| `nh-016` | grammar | The number of returned forms have doubled this week. | The number of returned forms has doubled this week. | 2057.5 | The number of returned forms has doubled this week. |
| `nh-017` | grammar | This technician don't carry spare batteries. | This technician doesn't carry spare batteries. | 2012.4 | This technician doesn't carry spare batteries. |
| `nh-018` | grammar | One of the applications are missing the consent page. | One of the applications is missing the consent page. | 1895.6 | One of the applications is missing the consent page. |
| `nh-019` | grammar | Yesterday, we send the signed contract to the client. | Yesterday, we sent the signed contract to the client. | 2316.8 | Yesterday, we sent the signed contract to the client. |
| `nh-020` | grammar | The reports was prepared before the inspection began. | The reports were prepared before the inspection began. | 1628.6 | The reports were prepared before the inspection began. |
| `nh-021` | grammar | She has wrote a note for the morning shift. | She has written a note for the morning shift. | 1945.7 | She has written a note for the morning shift. |
| `nh-022` | grammar | I has already saved the revised itinerary. | I have already saved the revised itinerary. | 1462.4 | I have already saved the revised itinerary. |
| `nh-023` | punctuation | After the meeting ends we will publish the agenda. | After the meeting ends, we will publish the agenda. | 1908.4 | After the meeting ends, we will publish the agenda. |
| `nh-024` | punctuation | The courier is here, the package was damaged. | The courier is here; the package was damaged. | 1895.9 | The courier is here; the package was damaged. |
| `nh-025` | punctuation | The hall is empty, the doors are locked. | The hall is empty, and the doors are locked. | 1898.4 | The hall is empty; the doors are locked. |
| `nh-026` | punctuation | The forecast looks clear, however, the radar shows a storm. | The forecast looks clear, however, radar shows a storm. | 2381.2 | The forecast looks clear; however, the radar shows a storm. |
| `nh-027` | punctuation | Please gather the forms and, review the signatures. | Please gather the forms and review the signatures. | 1893.4 | Please gather the forms and review the signatures. |
| `nh-028` | punctuation | The reservation notice, is attached to the email. | The reservation notice is attached to the email. | 2100.9 | The reservation notice is attached to the email. |
| `nh-029` | punctuation | Before you review the invoice please check the totals. | Before you review the invoice, please check the totals. | 2076.8 | Before you review the invoice, please check the totals. |
| `nh-030` | punctuation | The musicians instruments were stored in numbered cases. | The musicians' instruments were stored in numbered cases. | 2048.1 | The musicians' instruments were stored in numbered cases. |
| `nh-031` | spelling | Please recieve the confirmation before the end of the day. | Please receive the confirmation before the end of the day. | 2356.0 | Please receive the confirmation before the end of the day. |
| `nh-032` | spelling | The team will issue a seperate key for the equipment room. | The team will issue a separate key for the equipment room. | 2218.0 | The team will issue a separate key for the equipment room. |
| `nh-033` | spelling | The error occured during the final verification step. | The error occurred during the final verification step. | 1889.7 | The error occurred during the final verification step. |
| `nh-034` | spelling | We definately need approval before changing the access policy. | We definitely need approval before changing the access policy. | 2245.3 | We definitely need approval before changing the access policy. |
| `nh-035` | spelling | The enviroment variable controls the retry interval. | The environment variable controls the retry interval. | 2341.9 | The environment variable controls the retry interval. |
| `nh-036` | spelling | A written warning is neccessary before access is suspended. | A written warning is necessary before access is suspended. | 2248.8 | A written warning is necessary before access is suspended. |
| `nh-037` | spelling | The coordinator accepted responsibilty for the scheduling error. | The coordinator accepted responsibility for the scheduling error. | 1776.3 | The coordinator accepted responsibility for the scheduling error. |
| `nh-038` | spelling | Please mark the deadline on your calender. | Please mark the deadline on your calendar. | 1441.3 | Please mark the deadline on your calendar. |
| `nh-039` | spelling | The successfull candidate will lead the next project phase. | The successful candidate will lead the next project phase. | 1740.9 | The successful candidate will lead the next project phase. |
| `nh-040` | spelling | The hotel offers accomodation near the conference center. | The hotel offers accommodation near the conference center. | 1616.9 | The hotel offers accommodation near the conference center. |
| `nh-041` | clarity | We must make a decision before noon. | We must make a decision before noon. | 1586.4 | We must make a decision before noon. |
| `nh-042` | clarity | In order to receive a refund, keep the original receipt. | In order to receive a refund, keep the original receipt. | 2490.6 | In order to receive a refund, keep the original receipt. |
| `nh-043` | clarity | Due to the fact that the courier took a wrong turn, delivery was delayed. | Due to the fact that the courier took the wrong turn, delivery was delayed. | 2802.6 | Due to the fact that the courier took a wrong turn, delivery was delayed. |
| `nh-044` | clarity | The service has the ability to restore deleted entries. | The service has the ability to restore deleted entries. | 1753.6 | The service has the ability to restore deleted entries. |
| `nh-045` | clarity | We should reach a conclusion before the break. | We should reach a conclusion before the break. | 1880.7 | We should conclude the break. |
| `nh-046` | clarity | The delay continued for a period of time. | The delay continued for a period of time. | 2032.8 | The delay continued for a period of time. |
| `nh-047` | style | Basically, the gallery closes at six on weekdays. | Basically, the gallery closes at six on weekdays. | 2352.7 | Basically, the gallery closes at six on weekdays. |
| `nh-048` | style | I think that the revised route is safer for pedestrians. | I think that the revised route is safer for pedestrians. | 2219.1 | I think that the revised route is safer for pedestrians. |
| `nh-049` | style | Maybe we could move the planning call to Thursday. | Maybe we could move the planning call to Thursday. | 2061.6 | Maybe we could move the planning call to Thursday. |
| `nh-050` | style | I just wanted to confirm the room reservation. | I just wanted to confirm the room reservation. | 2000.6 | I just wanted to confirm the room reservation. |
