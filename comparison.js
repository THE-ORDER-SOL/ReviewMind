globalThis.BENCHMARK = {
  "baseline": {
    "accuracy": 0.7881005408845052,
    "macro": 0.6414687663865148,
    "classes": {
      "neg": {
        "precision": 0.7114914425427873,
        "recall": 0.7302383939774153,
        "f1-score": 0.7207430340557276,
        "support": 797.0
      },
      "neu": {
        "precision": 0.2891891891891892,
        "recall": 0.311046511627907,
        "f1-score": 0.29971988795518206,
        "support": 344.0
      },
      "pos": {
        "precision": 0.9150460593654043,
        "recall": 0.8931068931068931,
        "f1-score": 0.903943377148635,
        "support": 2002.0
      }
    },
    "matrix": [
      [
        582,
        134,
        81,
        0
      ],
      [
        152,
        107,
        85,
        0
      ],
      [
        84,
        129,
        1788,
        1
      ]
    ]
  },
  "distilbert": {
    "accuracy": 0.8125994272987591,
    "macro": 0.6900406699517067,
    "classes": {
      "neg": {
        "precision": 0.769433465085639,
        "recall": 0.7327478042659975,
        "f1-score": 0.7506426735218509,
        "support": 797.0
      },
      "neu": {
        "precision": 0.3425531914893617,
        "recall": 0.4680232558139535,
        "f1-score": 0.3955773955773956,
        "support": 344.0
      },
      "pos": {
        "precision": 0.945141065830721,
        "recall": 0.9035964035964036,
        "f1-score": 0.9239019407558733,
        "support": 2002.0
      }
    },
    "matrix": [
      [
        584,
        170,
        43,
        0
      ],
      [
        121,
        161,
        62,
        0
      ],
      [
        54,
        139,
        1809,
        0
      ]
    ]
  },
  "train": 10998,
  "val": 1572,
  "test": 3143,
  "history": [
    {
      "epoch": 1,
      "train_loss": 0.6611157593770035,
      "val_macro": 0.677350276779637,
      "val_accuracy": 0.7964376590330788,
      "seconds": 31.5
    },
    {
      "epoch": 2,
      "train_loss": 0.461472562205837,
      "val_macro": 0.692977926725832,
      "val_accuracy": 0.8142493638676844,
      "seconds": 32.2
    },
    {
      "epoch": 3,
      "train_loss": 0.3557427659838075,
      "val_macro": 0.6832853296669588,
      "val_accuracy": 0.8142493638676844,
      "seconds": 33.1
    }
  ],
  "best_epoch": 2,
  "seed": 42,
  "max_length": 128,
  "batch": 24,
  "bf16": true
};
