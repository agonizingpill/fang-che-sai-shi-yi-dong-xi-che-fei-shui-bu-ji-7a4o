import numpy as np
from sklearn.covariance import MinCovDet

HOLDOUT = 9


def features(row):
    return [row['expected_l'] - row['actual_l'], row['cloud_ntu']]


def fit(rows):
    """Fit a robust model on a bay's signed baseline readings.

    The last nine signed rows are held out and only used to obtain the 0.95
    quantile cutoff, matching the operator described in the README.
    """
    base, verify = rows[:-HOLDOUT], rows[-HOLDOUT:]
    model = MinCovDet(random_state=24, support_fraction=.8).fit([features(x) for x in base])
    cutoff = float(np.quantile(model.mahalanobis([features(x) for x in verify]), .95))
    return model, cutoff


def distance(model, row):
    return float(model.mahalanobis([features(row)])[0])


def calculate(data):
    model, cutoff = fit(data['reference'])
    score = distance(model, data['candidate'])
    return {'distance': round(score, 5), 'cutoff': round(cutoff, 5),
            'holdout': min(HOLDOUT, len(data['reference'])), 'train': max(0, len(data['reference']) - HOLDOUT)}
