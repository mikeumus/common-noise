# The film

88 seconds, 1080p, 24 fps, built entirely by code. It needs Blender 5, ffmpeg, and Python with numpy and Pillow.

```sh
python3 voice.py      # narration; setup is described at the top of the file. Or put your own WAVs in build/voice
./render.sh           # every frame, about 20 minutes on a laptop; safe to stop and restart
python3 mix.py        # music, effects, captions and both MP4s
python3 thumb.py      # the still picture used for sharing
```

Scene lengths follow the voice files. After changing the voice, delete `build/frames` and render again.

The bar chart shows the numbers on the [evidence page](https://commonnoise.org/evidence/). Everything else in the film is illustration.

**Credits.** Voice: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0), voice `af_heart`. Typeface: [Inter](https://rsms.me/inter/) (SIL Open Font License), from Blender. Music and effects are synthesised in `mix.py`.

The website's moving map is the same scene with a camera that ends where it began, so it repeats without a jump:

```sh
blender -b --factory-startup -P film.py -- map --loop --size 1280x720 --out build/map-loop
ffmpeg -framerate 24 -i build/map-loop/%05d.jpg -vf scale=1120:630 -c:v libx264 -crf 28 -pix_fmt yuv420p -movflags +faststart ../media/map-loop.mp4
```
