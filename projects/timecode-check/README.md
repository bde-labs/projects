# timecode-check

Check CSV clip lists offline. Use synthetic data only: made-up clip names, no team or player names, and no game data.

From this directory, run `python3 -B -m timecode_check.cli --rate 29.97 samples/df2997.csv`. Use `-` as the file to read standard input. The closed rate list is 23.976, 24, 25, 29.97, 30, 50, 59.94, and 60; 119.88 is not supported. Drop-frame is allowed only at 29.97 (2 labels) and 59.94 (4 labels). A `:` label at either rate is valid non-drop.

The drop-frame rule is written from its plain statement, with no code or text from FFmpeg, gpac, CCExtractor, OpenTimelineIO, or SMPTE ST 12-1. Whether OpenTimelineIO rejects non-existent drop-frame labels was not checked. This tool does not read video, EDL, FCPXML, AAF, or Sportscode XML.

Exit code 0 means no findings; 1 means findings were reported; 2 means an argument or input error.
