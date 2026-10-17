"""Repeat e49's real request with the MTP draft head; separate runs do not establish a speedup."""

from e49_m4_pro_request import main


if __name__ == "__main__":
    main(default_output="bench/results/e50_m4_pro_draft_request.json", require_mtp=True)
