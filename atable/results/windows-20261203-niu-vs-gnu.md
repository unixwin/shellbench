# A-table run 20261203-144456

- subject: `D:\orca-targets\o5-shellbench\release\niu.exe` (rubash   git acc2eab74990)
- oracle: `D:\Git\usr\bin\bash.exe` (GNU bash, version 5.2.37(1)-release (x86_64-pc-msys))
- platform: windows-x86_64; pin: none; priority: above
- reps: 5 (startup 20), interleaved, medians, seconds

| case | subj wall | subj user | oracle wall | oracle user | ratio wall | ratio user | stdout sha | rc |
|---|---|---|---|---|---|---|---|---|
| arith_20k | 0.2434 | 0.3281 | 0.2015 | 0.1719 | 1.21x | 1.91x | ok | ok |
| comsub_loop | 0.0890 | 0.1250 | 17.7700 | 5.2188 | 0.01x | 0.02x | ok | ok |
| floor_flat | 0.6406 | 0.6406 | 0.1067 | 0.0781 | 6.00x | 8.20x | ok | ok |
| floor_if | 0.2744 | 0.2656 | 0.1041 | 0.0625 | 2.64x | 4.25x | ok | ok |
| floor_if_redir | 0.2558 | 0.2500 | 0.1097 | 0.0469 | 2.33x | n/m | ok | ok |
| floor_redir | 0.3792 | 0.3906 | 0.2235 | 0.0938 | 1.70x | 4.17x | ok | ok |
| func_2k | 0.1252 | 0.1094 | 0.0690 | 0.0469 | 1.82x | n/m | ok | ok |
| pipe_200 | 0.0519 | 0.0469 | 5.2098 | 1.7188 | 0.01x | n/m | ok | ok |
| spawn_true | 8.4092 | 2.5156 | 7.6434 | 2.7969 | 1.10x | 0.90x | ok | ok |
| startup_colon | 0.0371 | 0.0156 | 0.0527 | 0.0156 | 0.70x | n/m | ok | ok |
| startup_echo | 0.0433 | 0.0156 | 0.0579 | 0.0156 | 0.75x | n/m | ok | ok |

Gate log:

- gate[arith_20k]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=11% after 20s (proceeding)
- gate[comsub_loop]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=20% after 20s (proceeding)
- gate[floor_flat]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=18% after 20s (proceeding)
- gate[floor_if]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=16% after 20s (proceeding)
- gate[floor_if_redir]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=18% after 20s (proceeding)
- gate[floor_redir]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=19% after 20s (proceeding)
- gate[func_2k]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=19% after 20s (proceeding)
- gate[pipe_200]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=20% after 20s (proceeding)
- gate[spawn_true]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=15% after 20s (proceeding)
- gate[startup_colon]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=15% after 20s (proceeding)
- gate[startup_echo]: LOAD-FLAGGED load1=n/a cargo+rustc=6 cpu_busy=17% after 20s (proceeding)
