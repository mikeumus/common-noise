# Phones

A phone's covered camera still produces faint electrical noise. A web page can read the picture and turn that noise into bits, with no app to install. We're building and testing that page now. It hasn't run on a real phone yet.

| Phone | Label | Random counts | Radio noise | What it needs |
|---|---|---|---|---|
| Android, in Chrome | Could work | From the covered camera | From a USB or Bluetooth radio, perhaps later | The test page, then trials on real phones |
| iPhone, in Safari | Could work | From the covered camera | No. Safari can't reach USB or Bluetooth radios | The test page, then trials on real phones |

## What we know

- **A closed camera can give real noise.** In 2007 researchers covered a Nokia N73's camera and measured 3.2 to 3.9 bits of randomness in each colour value, assuming pixels and frames are independent. [1]
- **The simple way fails.** In the same study, raw pixel values and the lowest bit of single pixels failed standard tests. Combining many pixels into one parity bit mostly passed. [1]
- **Some phones switch the picture off.** Two other phones in that study turned the camera off when it was covered, unless the chip was hot. A finger that lets in a little light may work better than a perfect seal. [1]
- **Another phone study used light, not a cover.** The well-known 2014 "quantum" phone result lit the camera evenly and read raw sensor data. Web pages can't get raw sensor data. [2]
- **Phones clean up the picture.** Chrome on Android asks the camera for fast noise reduction. That may remove the very thing we need. [3]
- **The screen has to stay on.** iPhones stop the camera for pages in the background, and Android does the same for apps. Expect gaps, a warm phone and battery use. [4] [5]

## What nobody has shown

We found no test of a covered camera, read through a web page, on a modern phone. So camera counts will be labelled as their own kind. They won't join a study until they have been shown to be good.

## Sources

1. [Krhovják and others, 2007](https://www.fi.muni.cz/~xsvenda/docs/RNG_nordsec07.pdf)
2. [Sanguinetti and others, 2014](https://arxiv.org/abs/1405.0435)
3. [Chromium's Android camera code](https://raw.githubusercontent.com/chromium/chromium/main/media/capture/video/android/java/src/org/chromium/media/VideoCaptureCamera2.java)
4. [WebKit bug 172200](https://bugs.webkit.org/show_bug.cgi?id=172200)
5. [Android 9 behaviour changes](https://developer.android.com/about/versions/pie/android-9.0-changes-all)
6. Browser support for [USB](https://github.com/mdn/browser-compat-data/blob/main/api/USB.json) and [Bluetooth](https://github.com/mdn/browser-compat-data/blob/main/api/Bluetooth.json)
