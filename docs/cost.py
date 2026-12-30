"""Monthly running cost of the AWS design, in USD. Unit prices: AWS price list, eu-central-1, read 30 December 2026.
Volumes and token counts are assumptions, written here so that anyone can change them. Tax and support are not included."""
S3_GB, LAMBDA_GB_S, ATHENA_TB = 0.0245, 0.0000166667, 5.00
SMALL, LARGE = (0.11, 0.55), (2.20, 11.00)           # Claude Haiku 5.5 and Sonnet 5.5 on Bedrock, per million tokens in, out
PLAN, ANSWER = (1100, 60), (900, 150)                # assumed tokens in, out for each step of a question
PARQUET = 0.12                                       # assumed Parquet size as a share of the JSON size


def tokens(count, price):
    return (count[0] * price[0] + count[1] * price[1]) / 1e6


def month(orders_a_day: int, questions_a_day: int, plan=SMALL, answer=LARGE) -> dict:
    gb_day = (orders_a_day * 2 * 600 + orders_a_day * 4.2 * 230) / 1e9
    scan = lambda gb: max(0.01, gb) / 1000 * ATHENA_TB  # Athena bills at least 10 MB per query
    return dict(
        storage=gb_day * 395 * (1 + PARQUET) * S3_GB,                       # 13 months of raw files plus tables
        pipeline=30 * 2 * 600 * 3 * LAMBDA_GB_S,                            # two steps, ten minutes each, 3 GB
        queries=30 * (200 * scan(gb_day * 30 * PARQUET) + 60 * scan(gb_day * 4 * PARQUET)),
        models=30 * questions_a_day * (tokens(PLAN, plan) + tokens(ANSWER, answer)))


if __name__ == "__main__":
    for size in ((400, 500), (40_000, 5_000)):
        c = month(*size)
        print(size, {k: round(v, 2) for k, v in c.items()}, "total", round(sum(c.values()), 2),
              "| models if all large:", round(month(*size, plan=LARGE)["models"], 2), "| all small:", round(month(*size, answer=SMALL)["models"], 2))
