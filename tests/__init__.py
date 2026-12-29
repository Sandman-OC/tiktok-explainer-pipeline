# A test run draws, encodes and speaks like make does, and is often run in a
# loop, so each run first waits out a game the same way make's steps do.
from tiktok import gamehold

gamehold.wait_while_playing("test run")
