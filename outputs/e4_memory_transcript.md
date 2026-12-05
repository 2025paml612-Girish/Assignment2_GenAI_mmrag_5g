# E4 - Multi-turn conversation with short-term memory

Memory design: last N turns per session (query, standalone query, answer, entities, cited docs). Follow-ups are detected (anaphora / leading 'and' / no own entity) and rewritten by carrying over the previous entities; documents cited in the previous turn get a retrieval boost. A SQLite answer cache (long-term memory) returns repeated questions with zero LLM tokens.

## with memory

**Turn 1 - user:** What eCPRI one-way latency was measured in the fronthaul tests of Site-754?
- standalone query: `What eCPRI one-way latency was measured in the fronthaul tests of Site-754?`
- answer: The eCPRI one-way latency measured in the fronthaul tests of Site-754 was 76 us [1].
- sources: fh_test_site754.pptx p.3 (table)
- correct: yes

**Turn 2 - user:** Which VLAN carries its fronthaul traffic in the topology diagram?
- standalone query: `Which VLAN carries its fronthaul traffic in the topology diagram (regarding Site-754)?`
- answer: The VLAN carrying fronthaul traffic in the topology diagram for Site-754 is VLAN 2754 [1].
- sources: fh_test_site754.pptx p.4 (image)
- correct: yes

**Turn 3 - user:** And what software build does the O-DU there run?
- standalone query: `And what software build does the O-DU there run (regarding Site-754)?`
- answer: The O-DU at Site-754 runs software build R24.2.8 [1].
- sources: fh_test_site754.pptx p.2 (text)
- correct: yes

## without memory

**Turn 1 - user:** What eCPRI one-way latency was measured in the fronthaul tests of Site-754?
- standalone query: `What eCPRI one-way latency was measured in the fronthaul tests of Site-754?`
- answer: The eCPRI one-way latency measured in the fronthaul tests of Site-754 was 76 us [1].
- sources: fh_test_site754.pptx p.3 (table)
- correct: yes

**Turn 2 - user:** Which VLAN carries its fronthaul traffic in the topology diagram?
- standalone query: `Which VLAN carries its fronthaul traffic in the topology diagram?`
- answer: [1], [2], [3], and [4] citations show that the VLAN carrying fronthaul traffic in the topology diagrams is VLAN 2754, VLAN 2670, VLAN 2320, and VLAN 2180 respectively. [n]
- sources: fh_test_site754.pptx p.4 (image), fh_test_site670.pptx p.4 (image), fh_test_site320.pdf p.3 (image), fh_test_site180.pdf p.3 (image)
- correct: yes

**Turn 3 - user:** And what software build does the O-DU there run?
- standalone query: `And what software build does the O-DU there run?`
- answer: The O-DU runs software build R25.3.473 [1] and R24.5.325 [2].
- sources: release_note_473.pdf p.1 (text), release_note_325.pdf p.1 (text)
- correct: no
