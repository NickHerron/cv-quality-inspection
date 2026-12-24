# Evaluation notes

Classical inspection was scored on the committed sample packs. Failure rows stay visible in the Evaluation view.

## Synthetic coupons

Coupon demo and hold-out images were compared with `coupon-good-ref`.

- Image-level accuracy: 1.00 on the 8 coupon demo/hold-out images
- Mean defect IoU on defective coupons: 0.7895
- Acceptable coupons stayed `accept` with no findings

A missing hole is not visible to residual checks unless a reference image is supplied.

## DAGM 2007 Class 1

Held-out committed Test subset: 10 images.

- Image-level accuracy: 0.50
- Mean defect IoU: 0.0437
- Failures: 10 of 10, from false alarms on normal texture, missed defects, or weak localization

Full Class 1 Test split, classical pipeline:

- Accuracy: 0.1843
- F1: 0.2222
- Mean defect IoU on defective images: 0.0392

These numbers show that the classical coupon pipeline is not a general texture inspector.

## Learned comparison

A logistic regression on nine texture statistics was trained on the DAGM Class 1 Train split and scored on the held-out Test split.

- Learned accuracy: 0.6330
- Learned F1: 0.2437
- Learned model does not emit overlays

The learned image-level model improved accuracy, but F1 did not beat the classical baseline by 0.10 and the model cannot highlight defect regions. The shipped system remains classical. See `docs/learned_comparison.json`.
