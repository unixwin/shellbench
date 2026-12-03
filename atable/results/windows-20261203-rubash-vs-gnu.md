# A-table run 20261203-141521

- subject: `D:\orca-targets\o5-shellbench\release\rubash.exe` (build: acc2eab74 (release))
- oracle: `D:\Git\usr\bin\bash.exe` (GNU bash, version 5.2.37(1)-release (x86_64-pc-msys))
- platform: windows-x86_64; pin: none; priority: above
- reps: 5 (startup 20), interleaved, medians, seconds

| case | subj wall | subj user | oracle wall | oracle user | ratio wall | ratio user | stdout sha | rc |
|---|---|---|---|---|---|---|---|---|
| arith_200k | 2.7582 | 2.5156 | 1.7227 | 1.5469 | 1.60x | 1.63x | ok | ok |
| arith_20k | 0.2656 | 0.2344 | 0.1932 | 0.1562 | 1.37x | 1.50x | ok | ok |
| array_arith_read_8000 | 0.3050 | 0.2500 | 0.1554 | 0.0938 | 1.96x | 2.67x | ok | ok |
| array_braced_read_8000 | 0.4024 | 0.3594 | 0.1539 | 0.0938 | 2.61x | 3.83x | ok | ok |
| array_fill_30000 | 0.8979 | 0.8125 | 0.3138 | 0.2656 | 2.86x | 3.06x | ok | ok |
| array_fill_4000 | 0.1365 | 0.1250 | 0.0895 | 0.0469 | 1.52x | n/m | ok | ok |
| array_iterate_10000 | 0.4361 | 0.1875 | 0.2431 | 0.1094 | 1.79x | 1.71x | ok | ok |
| array_iterate_20000 | 0.4455 | 0.3750 | 0.2138 | 0.1406 | 2.08x | 2.67x | ok | ok |
| array_iterate_40000 | 0.6386 | 0.5469 | 0.3035 | 0.2500 | 2.10x | 2.19x | ok | ok |
| array_literal_100k | 0.7099 | 0.5625 | 0.4874 | 0.3594 | 1.46x | 1.57x | ok | ok |
| assign_20k | 0.9649 | 0.9375 | 0.1160 | 0.0625 | 8.32x | 15.00x | ok | ok |
| assoc_fill_100k | 3.0621 | 2.6719 | 1.2136 | 0.9844 | 2.52x | 2.71x | ok | ok |
| big_scalar | 0.2739 | 0.0938 | 0.0889 | 0.0469 | 3.08x | n/m | ok | ok |
| comsub_loop | 0.0572 | 0.0469 | 16.3658 | 5.0156 | 0.00x | n/m | ok | ok |
| comsub_nest50 | 0.5356 | 0.4531 | 0.8695 | 0.2812 | 0.62x | 1.61x | ok | ok |
| declare_p_dump | 0.3754 | 0.3594 | 0.2594 | 0.2344 | 1.45x | 1.53x | ok | ok |
| floor_flat | 0.6661 | 0.6406 | 0.0853 | 0.0625 | 7.81x | 10.25x | ok | ok |
| floor_if | 0.1905 | 0.1719 | 0.0710 | 0.0625 | 2.68x | 2.75x | ok | ok |
| floor_if_redir | 0.1880 | 0.1562 | 0.0975 | 0.0469 | 1.93x | n/m | ok | ok |
| floor_redir | 0.2567 | 0.1875 | 0.1716 | 0.0938 | 1.50x | 2.00x | ok | ok |
| func_20k | 0.6463 | 0.6250 | 0.2394 | 0.2188 | 2.70x | 2.86x | ok | ok |
| func_2k | 0.0867 | 0.0625 | 0.0747 | 0.0312 | 1.16x | n/m | ok | ok |
| heredoc_10mb | 0.6817 | 0.4688 | 0.2497 | 0.1094 | 2.73x | 4.29x | ok | ok |
| pipe_200 | 0.0507 | 0.0156 | 6.2193 | 2.1250 | 0.01x | n/m | ok | ok |
| pos_5000 | 0.2861 | 0.2344 | 0.1417 | 0.1094 | 2.02x | 2.14x | ok | ok |
| read_loop_100k | 5.7681 | 4.6719 | 3.2439 | 2.0625 | 1.78x | 2.27x | ok | ok |
| spawn_true | 8.4376 | 2.7969 | 7.6949 | 2.8906 | 1.10x | 0.97x | ok | ok |
| startup_colon | 0.0247 | 0.0078 | 0.0533 | 0.0156 | 0.46x | n/m | ok | ok |
| startup_echo | 0.0295 | 0.0078 | 0.0528 | 0.0156 | 0.56x | n/m | ok | ok |
| string_ops | 4.2202 | 4.1562 | 0.7621 | 0.7188 | 5.54x | 5.78x | ok | ok |

Gate log:

- gate[arith_200k]: LOAD-FLAGGED load1=n/a cargo+rustc=15 cpu_busy=87% after 20s (proceeding)
- gate[arith_20k]: LOAD-FLAGGED load1=n/a cargo+rustc=16 cpu_busy=65% after 20s (proceeding)
- gate[array_arith_read_8000]: LOAD-FLAGGED load1=n/a cargo+rustc=19 cpu_busy=90% after 20s (proceeding)
- gate[array_braced_read_8000]: LOAD-FLAGGED load1=n/a cargo+rustc=14 cpu_busy=50% after 20s (proceeding)
- gate[array_fill_30000]: LOAD-FLAGGED load1=n/a cargo+rustc=14 cpu_busy=54% after 20s (proceeding)
- gate[array_fill_4000]: LOAD-FLAGGED load1=n/a cargo+rustc=12 cpu_busy=81% after 20s (proceeding)
- gate[array_iterate_10000]: LOAD-FLAGGED load1=n/a cargo+rustc=16 cpu_busy=80% after 20s (proceeding)
- gate[array_iterate_20000]: LOAD-FLAGGED load1=n/a cargo+rustc=16 cpu_busy=94% after 20s (proceeding)
- gate[array_iterate_40000]: LOAD-FLAGGED load1=n/a cargo+rustc=23 cpu_busy=60% after 20s (proceeding)
- gate[array_literal_100k]: LOAD-FLAGGED load1=n/a cargo+rustc=16 cpu_busy=78% after 20s (proceeding)
- gate[assign_20k]: LOAD-FLAGGED load1=n/a cargo+rustc=19 cpu_busy=91% after 20s (proceeding)
- gate[assoc_fill_100k]: LOAD-FLAGGED load1=n/a cargo+rustc=16 cpu_busy=93% after 20s (proceeding)
- gate[big_scalar]: LOAD-FLAGGED load1=n/a cargo+rustc=11 cpu_busy=30% after 20s (proceeding)
- gate[comsub_loop]: LOAD-FLAGGED load1=n/a cargo+rustc=15 cpu_busy=46% after 20s (proceeding)
- gate[comsub_nest50]: LOAD-FLAGGED load1=n/a cargo+rustc=23 cpu_busy=54% after 20s (proceeding)
- gate[declare_p_dump]: LOAD-FLAGGED load1=n/a cargo+rustc=17 cpu_busy=75% after 20s (proceeding)
- gate[floor_flat]: LOAD-FLAGGED load1=n/a cargo+rustc=17 cpu_busy=51% after 20s (proceeding)
- gate[floor_if]: LOAD-FLAGGED load1=n/a cargo+rustc=17 cpu_busy=44% after 20s (proceeding)
- gate[floor_if_redir]: LOAD-FLAGGED load1=n/a cargo+rustc=17 cpu_busy=50% after 20s (proceeding)
- gate[floor_redir]: LOAD-FLAGGED load1=n/a cargo+rustc=11 cpu_busy=31% after 20s (proceeding)
- gate[func_20k]: LOAD-FLAGGED load1=n/a cargo+rustc=11 cpu_busy=49% after 20s (proceeding)
- gate[func_2k]: LOAD-FLAGGED load1=n/a cargo+rustc=9 cpu_busy=23% after 20s (proceeding)
- gate[heredoc_10mb]: LOAD-FLAGGED load1=n/a cargo+rustc=9 cpu_busy=24% after 20s (proceeding)
- gate[pipe_200]: LOAD-FLAGGED load1=n/a cargo+rustc=9 cpu_busy=19% after 20s (proceeding)
- gate[pos_5000]: LOAD-FLAGGED load1=n/a cargo+rustc=9 cpu_busy=18% after 20s (proceeding)
- gate[read_loop_100k]: LOAD-FLAGGED load1=n/a cargo+rustc=9 cpu_busy=20% after 20s (proceeding)
- gate[spawn_true]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=19% after 20s (proceeding)
- gate[startup_colon]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=17% after 20s (proceeding)
- gate[startup_echo]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=15% after 20s (proceeding)
- gate[string_ops]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=19% after 20s (proceeding)
