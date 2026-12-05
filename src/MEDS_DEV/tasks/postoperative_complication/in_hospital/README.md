# Postoperative Complications During the Hospital Stay

These tasks predict, when the patient leaves the operating room after the first surgery of a hospital stay, whether a
postoperative complication is recorded before the stay ends. Only the first surgery of a stay is a prediction time:
datasets that record complications without a time of their own (MOVER places them at the hospital discharge) cannot tell
the complications of one surgery of a stay from those of the next, and a later prediction time would see the earlier
surgeries' complications in its label but not in its input. A stay whose first surgery has no operating-room times gives
no sample: the dataset's `surgery` predicate marks every surgery at its time, and the stay before the predicted surgery
must hold none.
