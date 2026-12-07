# MINDSPACE Quiz Module

This module contains the quiz content, engine, JSON history store, and the
CustomTkinter quiz pages.

## Files

```
engine.py       Quiz scoring, execution, and statistics
quiz_data.py    Existing quizzes and questions
storage.py      Local JSON history storage
quiz_page.py    Quiz selection, execution, and results UI
progress_page.py Quiz history and progress UI
launcher.py     Compatibility launcher; root main.py is canonical
```

## Run and test

```
py main.py
py -m unittest discover -s tests -v
```
