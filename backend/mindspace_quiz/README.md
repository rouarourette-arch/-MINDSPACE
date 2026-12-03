# MINDSPACE Mini-Quiz (mobile app, Python + Kivy)

The Mini-Quiz section of the MINDSPACE project as a phone app. It is written in
Python with Kivy, so the same code runs on a computer for testing and can be
packaged as an Android app.

## Features

- Choose a quiz from the list (6 quizzes: Mathematics, Science, History and Geography, Python Basics, Java Basics and Time Management; Python and Java have 12 questions, the others 6)
- Multiple-choice questions
- Answer validation: pick an option, press "Validate answer", see right or wrong with a short explanation
- Automatic score calculation
- Result summary: correct, incorrect, final score and a review of every question
- Quiz history saved on the device (JSON file)
- Performance tracking: each result is compared with the previous attempt, plus
  average, best score, trend and a bar chart of recent attempts

## Project layout

```
mindspace_quiz/
  main.py           Kivy app: screens, widgets, navigation
  engine.py         Quiz logic and statistics (no Kivy, easy to test)
  quiz_data.py      The quizzes and questions
  storage.py        Saves and loads the history as JSON
  buildozer.spec    Android packaging settings
  requirements.txt
  tests/test_engine.py
```

## Run on a computer

Needs Python 3.8 or newer.

```
pip install -r requirements.txt
python main.py
```

A phone-shaped window opens. Press Esc to go back to the home screen.

## Run the tests

```
python -m unittest discover -s tests
```

## Build the Android app

Buildozer works on Linux or macOS (on Windows, use WSL2).

```
pip install buildozer cython
buildozer android debug
```

The first build downloads the Android SDK and NDK and takes a long time. The
.apk appears in the `bin/` folder. To install it on a phone with USB debugging on:

```
buildozer android debug deploy run
```

## Where results are saved

In the app's private storage as `history.json` (Kivy's `user_data_dir`). On
Android this folder is removed when the app is uninstalled.

## Adding or editing questions

Open `quiz_data.py`. Each question has its text, four options, the index (0 to 3)
of the right option and a short explanation. Set `fixed=True` for options that
must keep their order, such as numbers or years. To add a quiz, add a `Quiz(...)`
entry to the `QUIZZES` list.

## Notes

- The Progress screen starts empty. "Load sample results" fills it with clearly
  marked example results so you can see the chart. "Clear history" removes them.
- The `buildozer.spec` and the app were checked on a computer; the Android build
  itself was not run here.
