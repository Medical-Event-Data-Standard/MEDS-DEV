"""The model of `meds_tab/lr`: a logistic regression on max-abs-scaled features, as one scikit-learn pipeline.

`meds-tab-model` builds `model_launcher.model` with Hydra and only calls its `fit` and `predict_proba`, then
pickles it, so `model.yaml` points `model_launcher.model._target_` here. The scaler is part of the pickled
model: it is fitted on the training split only and applied unchanged to the split `predict.py` scores.
(MEDS-Tab's own `normalization` option is not used: in meds-tab 0.7.1 each split's `TabularDataset` fits its
own scaler.)

`MaxAbsScaler` divides each column by its largest absolute value in the training split. It keeps the sparse
matrix sparse (zeros stay zeros) and puts presence flags, counts, recency and value sums on the same [-1, 1]
scale, so the l2 penalty weighs every feature alike and the solver converges far faster than on the raw
features.
"""

from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import MaxAbsScaler


def scaled_logistic_regression(penalty: str = "l2", **kwargs) -> Pipeline:
    """`MaxAbsScaler` followed by `LogisticRegression(**kwargs)`.

    MEDS-Tab's `logistic_regression` launcher passes `penalty: "l2"`. It is checked and not forwarded,
    because scikit-learn 1.8 deprecated the argument and 1.10 removed it. l2 is `LogisticRegression`'s
    default in every version `requirements.txt` allows.

    Examples:
        >>> model = scaled_logistic_regression(C=1.0, solver="lbfgs", max_iter=5000)
        >>> [name for name, _ in model.steps]
        ['maxabsscaler', 'logisticregression']
        >>> model[-1].max_iter
        5000
        >>> scaled_logistic_regression(penalty="l1")
        Traceback (most recent call last):
            ...
        ValueError: meds_tab/lr fits an l2-regularized logistic regression, not penalty='l1'
    """
    if penalty != "l2":
        raise ValueError(f"meds_tab/lr fits an l2-regularized logistic regression, not penalty={penalty!r}")
    return make_pipeline(MaxAbsScaler(), LogisticRegression(**kwargs))
