#!/bin/sh
# Claude Code statusLine (Research Harness D-021). Reads only the JSON Claude Code passes on stdin;
# no network, no polling, no timers.
#   ctx A/B P%  : tokens now in the context window (A) over the FULL window size (B); P = A*100/B
#                 (same denominator for count and percentage)
#   ac Q%       : Claude Code's used_percentage = share of the AUTO-COMPACT window (compaction at 100%)
#   used 5h/7d  : account rate-limit USAGE (consumed, not remaining); shown only when provided
exec /usr/bin/jq -rj '
  def k: if . >= 1000000 then "\(. / 100000 | floor / 10)M" elif . >= 1000 then "\(. / 1000 | floor)k" else "\(.)" end;
  def pct: if . == null then "–" else "\(. | floor)%" end;
  (.context_window // {}) as $c
  | ($c.total_input_tokens // 0) as $t | ($c.context_window_size // 0) as $w
  | [ ((.model.display_name // "?") + (if .effort.level then "·" + .effort.level else "" end)),
      ("ctx " + ($t | k) + "/" + ($w | k) + " " + (if $w > 0 then ($t * 100 / $w | pct) else "–" end)),
      ("ac " + ($c.used_percentage | pct)),
      (if .rate_limits then
         "used 5h " + (.rate_limits.five_hour.used_percentage | pct)
         + " 7d " + (.rate_limits.seven_day.used_percentage | pct)
       else empty end)
    ] | join(" │ ")'
