# SA-NAS-T

## Installation and usage

Install the packages in `requirements.txt` and run `Main.py` from this directory:

```bash
python -m pip install -r requirements.txt
python Main.py
```

## Demonstration settings

`Main.py` runs the `EXAMPLE` demonstration without an energy constraint. Its training and search parameters are demonstration settings. The paper uses `n_generations=200`, `n_child=5`, `n_mutations=1`, `n_epochs=100` and `multistart=5`. To enable the energy constraint, set `check_hw=True` and `life_hours_thr` to the required lifetime in hours.

## Dataset requirements

Each dataset requires `Datasets/<dataset>/Data/X_0000000.npy`, `Y_0000000.npy`, and the subsequent numbered samples, plus `fold_train_ind.pkl` and `fold_test_ind.pkl` in `Datasets/<dataset>/`. Signals have shape `(channels, samples)`. Binary labels are `-1/+1`; Multiclass labels are class indices `0` through `n_classes`. Only `EXAMPLE` data and fold indices are included.

## Sampling settings

Sampling settings for the paper:

| Dataset | `time_l` | `time_h` | time unit | `freq_l` | `freq_h` | `num_output` |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| Z24 | 50 | 655 | s | 20 | 50 | 2 |
| KW51 | 100 | 299 | s | 20 | 250 | 2 |
| CWRU | 30 | 85 | ms | 6000 | 12000 | 10 |
| AIRBUS | 20 | 60 | s | 150 | 1024 | 2 |

Upper sampling bounds are exclusive. Set `dataset` and `sensor_index` in `Main.py` for the selected data.

## Validation and feasibility

The validation split is 20% of each training fold. Multiclass precision, recall and F1 use macro averaging. The maximum number of feasibility attempts is `max_attempts=100`.
