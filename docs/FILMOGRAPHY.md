# Filmography ledger

Every credit Nathan Fielder has, from the Wikipedia filmography tables (film and television),
checked row by row against the vault. The point of this file is completeness: if a credit is
listed here with a vault id, the node must exist, and `tests/test_filmography.py` fails when
it does not. Credits he did not appear in, or appeared in only as himself in press, are not
listed.

Role column is what the credit actually is, because "in it" means four different jobs here:
performer, voice, writer or director, and producer.

## Film

The `era` field on each note is the period of his career, not the network. Bob's Burgers is
Fox, The League is FXX, The Simpsons is Fox, Rick and Morty is Adult Swim, Childrens Hospital
is Adult Swim, and all of them are filed under `comedy-central` because 2011 to 2018 is the
Comedy Central era of the career and the label is a time bucket.

| Year | Title | Credit | Vault id |
| --- | --- | --- | --- |
| 2006 | Morris | short; writer and director | morris |
| 2008 | Love and Cameras in America | documentary; director, editor, co-writer, appears | love-and-cameras-in-america |
| 2010 | Kelly 5-9 | short; Wikipedia credits him as director, IMDb and Letterboxd credit Derek Horn and put Fielder in the cast | kelly-5-9 |
| 2011 | Way Up There | short; writer and co-director | way-up-there |
| 2012 | Buyer's Market | short; director | buyers-market |
| 2014 | The Web | short made inside the Nathan for You episode "Souvenir Shop / E.L.A.I.F.F."; plays the manager, also writer, director, producer | the-web |
| 2015 | The Night Before | plays Joshua | the-night-before |
| 2017 | The Disaster Artist | plays Kyle Vogt | the-disaster-artist |
| 2021 | Marcel the Shell with Shoes On | voice of Justin | marcel-the-shell-with-shoes-on |
| 2026 | The History of Concrete | appears as himself | the-history-of-concrete |
| 2026 | You Can See Everything | co-director with Lance Oppenheim, producer, appears | you-can-see-everything |

## Television

| Year | Title | Credit | Vault id |
| --- | --- | --- | --- |
| 2007 | Canadian Idol | segment producer and writer | canadian-idol |
| 2008-2009 | This Hour Has 22 Minutes | plays Nathan, 9 episodes | this-hour-has-22-minutes |
| 2010 | Important Things with Demetri Martin | various characters, also segment director | important-things-demetri-martin |
| 2011 | Jon Benjamin Has a Van | plays Nathan, 10 episodes, creative consultant | jon-benjamin-has-a-van |
| 2011 | Nick Swardson's Pretend Time | plays Dan Hyannis, "Legalize Meth" | nick-swardson-pretend-time |
| 2012-2015 | Bob's Burgers | voice of Jordan and Nathan, 2 episodes | bobs-burgers |
| 2013-2014 | Drunk History | plays Bob Woodward, 2 episodes | drunk-history |
| 2013-2015 | Kroll Show | plays Tommy Rothchild, Douglas Dubois, Gil, 3 episodes | kroll-show |
| 2013-2017 | Nathan for You | creator, writer, director, executive producer, plays himself | nathan-for-you |
| 2014 | The League | plays Evan, "When Rafi Met Randy" | the-league |
| 2015 | The Simpsons | voice of Doug Blattner, "Sky Police" | the-simpsons-sky-police |
| 2015 | Childrens Hospital | plays Matthew Hauser, "Sperm Bank Heist" | childrens-hospital |
| 2015 | Rick and Morty | voice of Kyle, "The Ricks Must Be Crazy" | rick-and-morty |
| 2015 | The Grinder | plays Officer Collins, "Buckingham Malice" | the-grinder |
| 2016 | Animals. | voice of DJ Lab Rat, "Rats" | animals-tv |
| 2016 | Comedy Bang! Bang! | appears as himself | comedy-bang-bang |
| 2016 | Transparent | plays Seth, "When the Battle Is Over" | transparent |
| 2016 | David: Story of David | plays David, web series | david-story-of-david |
| 2017 | Tour de Pharmacy | plays Stu Ruckman, television film | tour-de-pharmacy |
| 2018 | Who Is America? | consulting producer, writer and co-director of episode 2, co-director of episode 4 | who-is-america |
| 2020-2023 | How To with John Wilson | executive producer | how-to-with-john-wilson |
| 2021 | Saturday Morning All Star Hits! | plays Corbee, "Tape 8: LIVE!" | saturday-morning-all-star-hits |
| 2022-present | The Rehearsal | creator, writer, director, executive producer, plays himself | the-rehearsal |
| 2023-2024 | The Curse | co-creator, writer, director, plays Asher Siegel | the-curse |

## Sub-nodes

Three works carry their own children rather than the other way round: `finding-frances` is the
Nathan for You finale and stands alone; `smokers-allowed` is a Nathan for You segment that the
museum section of the course depends on; and the four season one episode notes
(`rehearsal-s01e01-orange-juice-no-pulp` through `rehearsal-s01e04-the-fielder-method`) belong
to `the-rehearsal` by `part_of`.

Five works in the vault are not Fielder credits and are here because the course argues with
them: `the-dropout` (the Holmes drama, which Seyfried and Holmes are read against),
`inventing-anna` (the Netflix doubling the course sets beside it), `some-kind-of-heaven`
(Oppenheim's 2020 documentary, the film that first brought the two directors into contact),
`symbiopsychotaxiplasm` (Greaves's 1968 film, the earliest case of the layer shift the
method module is built on), and `bad-blood` (Carreyrou's 2018 book, the reporting the
Theranos dramas work from). `the-joe-schmo-show` is exempt for the same reason: the 2003
Spike TV hoax is in the vault as lineage the rehearsal argument reads against, not as a
credit. `borat` is exempt as well: Baron Cohen's 2006 mockumentary is not a Fielder
credit, and it is in the vault because it is the commercial-scale version of the premise
every later work in the graph modifies.
