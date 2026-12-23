# Repository Coverage

[Full report](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

| Name                                             |    Stmts |     Miss |   Branch |   BrPart |   Cover |   Missing |
|------------------------------------------------- | -------: | -------: | -------: | -------: | ------: | --------: |
| src/dparty\_stats/adapters/dparty/client.py      |      179 |        8 |       34 |        4 |     94% |137, 189-190, 206, 210, 212, 214, 231 |
| src/dparty\_stats/adapters/render/pictures.py    |      149 |        0 |       34 |        1 |     99% |127-\>exit |
| src/dparty\_stats/adapters/streamdock/actions.py |       80 |        2 |       14 |        0 |     98% |     34-35 |
| src/dparty\_stats/adapters/streamdock/runtime.py |      150 |        4 |       30 |        2 |     97% |41, 54-\>58, 66-67, 179 |
| src/dparty\_stats/application/presenter.py       |       45 |        1 |       14 |        1 |     97% |        75 |
| src/dparty\_stats/application/scheduler.py       |      155 |        1 |       34 |        2 |     98% |104, 191-\>exit |
| src/dparty\_stats/domain/backoff.py              |       25 |        1 |        8 |        1 |     94% |        35 |
| src/dparty\_stats/domain/stats.py                |       81 |        1 |       18 |        1 |     98% |       115 |
| src/dparty\_stats/main.py                        |       60 |        1 |        8 |        1 |     97% |        81 |
| **TOTAL**                                        | **1245** |   **19** |  **288** |   **13** | **98%** |           |

17 files skipped due to complete coverage.


## Setup coverage badge

Below are examples of the badges you can use in your main branch `README` file.

### Direct image

[![Coverage badge](https://raw.githubusercontent.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/python-coverage-comment-action-data/badge.svg)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This is the one to use if your repository is private or if you don't want to customize anything.

### [Shields.io](https://shields.io) Json Endpoint

[![Coverage badge](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/python-coverage-comment-action-data/endpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

Using this one will allow you to [customize](https://shields.io/endpoint) the look of your badge.
It won't work with private repositories. It won't be refreshed more than once per five minutes.

### [Shields.io](https://shields.io) Dynamic Badge

[![Coverage badge](https://img.shields.io/badge/dynamic/json?color=brightgreen&label=coverage&query=%24.message&url=https%3A%2F%2Fraw.githubusercontent.com%2FUno-Takashi%2FMiraBox-d-party-Stats-Plugin%2Fpython-coverage-comment-action-data%2Fendpoint.json)](https://htmlpreview.github.io/?https://github.com/Uno-Takashi/MiraBox-d-party-Stats-Plugin/blob/python-coverage-comment-action-data/htmlcov/index.html)

This one will always be the same color. It won't work for private repos. I'm not even sure why we included it.

## What is that?

This branch is part of the
[python-coverage-comment-action](https://github.com/marketplace/actions/python-coverage-comment)
GitHub Action. All the files in this branch are automatically generated and may be
overwritten at any moment.