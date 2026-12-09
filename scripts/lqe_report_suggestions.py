"""Report-only projection of independently reviewed suggestion candidates."""


def pending_report_candidates(final_artifact, candidate_artifact, review_artifact):
    """Use only validated, non-rejected candidates with explicitly uncertain checks.

    Call only after verifying the complete candidate/final/review artifact chain.
    This projection never changes the formal final artifact or corrected text.
    """
    if review_artifact is None:
        return {}
    excluded = {entry["id"] for entry in final_artifact["excluded_ids"]}
    routes = {entry["id"]: entry["risk_route"] for entry in candidate_artifact["routes"]}
    candidates = {entry["id"]: entry for entry in candidate_artifact["entries"]}
    output = {}
    for verdict in review_artifact["verdicts"]:
        segment_id = verdict["id"]
        if (
            segment_id not in excluded
            or routes.get(segment_id) != "independent_verifier"
            or verdict["decision"] != "human_required"
            or not verdict["reason_codes"]
        ):
            continue
        candidate = candidates.get(segment_id)
        if candidate is None or candidate["candidate_digest"] != verdict["candidate_digest"]:
            continue
        checks = [*verdict["semantic_verification"].values(), *verdict.get("rule_verifications", [])]
        statuses = {check["status"] for check in checks}
        if not statuses <= {"pass", "uncertain"} or "uncertain" not in statuses:
            continue
        output[segment_id] = {
            "reference_target": candidate["reference_target"],
            "reason_codes": list(verdict["reason_codes"]),
        }
    return output


def select_report_suggestion(seg, entry, errs, is_protected, review_policy,
                             reference_suggestions, pending_suggestions):
    """Return (text, status, note), without altering reviewed or corrected data."""
    if is_protected:
        return "", "已保护", ""
    if (
        not review_policy["minor_edits_allowed"]
        and errs
        and not any(issue.get("severity") in {"Major", "Critical"} for issue in errs)
    ):
        return "", "未生成建议，需人工处理", ""
    reference = reference_suggestions.get(seg["id"])
    if reference is not None:
        return reference, "建议待确认", ""
    corrected = entry.get("corrected")
    unresolved = any(issue.get("needs_confirmation") is True or issue.get("edit") is None for issue in errs)
    if corrected is not None and not unresolved:
        return corrected, "可直接采用", ""
    # A verified local correction is preferable to an uncertain full rewrite.
    if corrected is not None:
        return corrected, "部分修正，仍需确认", ""
    if review_policy["mode"] == "full" and errs:
        pending = pending_suggestions.get(seg["id"])
        if pending is not None:
            note = "候选未通过独立验收，仅供人工参考；待确认原因：" + ", ".join(pending["reason_codes"])
            return pending["reference_target"], "建议待确认", note
    if errs:
        return "", "未生成建议，需人工处理", ""
    return "", "", ""
