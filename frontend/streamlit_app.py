
import requests
import streamlit as st

st.set_page_config(
    page_title="SchemeSaathi AI",
    page_icon="🤝",
    layout="wide"
)

API_URL = "http://127.0.0.1:8000/api/v1/assist"

st.title("🤝 SchemeSaathi AI")
st.caption("Agentic Citizen Assistance Prototype | GENISYS")

st.warning(
    "DEMO PROTOTYPE: The current scheme corpus contains synthetic records "
    "only. These are not official government schemes and must not be used "
    "for real eligibility decisions."
)

st.markdown(
    "Enter the information you know. You can leave unknown fields blank. "
    "The system will ask for required information instead of assuming it."
)


def optional_int(value):
    value = value.strip()
    return int(value) if value else None


def optional_float(value):
    value = value.strip()
    return float(value) if value else None


# sourcery skip: remove-unused-enumerate
with st.form("citizen_profile"):
    st.subheader("1. Citizen profile")

    col1, col2 = st.columns(2)

    with col1:
        name = st.text_input("Name", value="Demo Citizen")
        state = st.text_input(
            "State / Union Territory",
            placeholder="Example: Rajasthan"
        )
        occupation = st.selectbox(
            "Occupation",
            [
                "Not provided",
                "farmer",
                "agricultural_worker",
                "student",
                "self_employed",
                "other"
            ]
        )
        age_text = st.text_input(
            "Age",
            placeholder="Leave blank if unknown"
        )

    with col2:
        income_text = st.text_input(
            "Annual household income (INR)",
            placeholder="Leave blank if unknown"
        )
        land_text = st.text_input(
            "Landholding (acres)",
            placeholder="Leave blank if unknown or not applicable"
        )
        language = st.selectbox(
            "Preferred language",
            ["Hindi", "English"]
        )

    st.subheader("2. Consent")

    consent = st.checkbox(
        "I consent to processing this demo profile locally."
    )

    submitted = st.form_submit_button(
        "Find potential scheme matches",
        type="primary"
    )


if submitted:
    if not consent:
        st.error("Please provide consent before submitting your profile.")
    else:
        try:
            age = optional_int(age_text)
            income = optional_int(income_text)
            land = optional_float(land_text)

            if age is not None and not 0 <= age <= 120:
                raise ValueError("Age must be between 0 and 120.")

            if income is not None and income < 0:
                raise ValueError("Income cannot be negative.")

            if land is not None and land < 0:
                raise ValueError("Landholding cannot be negative.")

            payload = {
                "name": name.strip() or "Citizen",
                "state": state.strip() or None,
                "occupation": (
                    None if occupation == "Not provided"
                    else occupation
                ),
                "age": age,
                "annual_income_inr": income,
                "land_holding_acres": land,
                "preferred_language": language,
                "consent": True
            }

            with st.spinner("Processing your profile..."):
                response = requests.post(
                    API_URL,
                    json=payload,
                    timeout=30
                )

            if response.status_code != 200:
                try:
                    detail = response.json().get(
                        "detail", "Request failed."
                    )
                except ValueError:
                    detail = response.text

                st.error(f"API error: {detail}")

            else:
                data = response.json()

                st.divider()
                st.subheader("3. Assistance results")

                if data["status"] == "needs_clarification":
                    st.info(data["summary"])

                    st.markdown("**Required information missing:**")
                    for item in data["missing_information"]:
                        st.write(f"- {item}")

                elif data["status"] == "no_matches":
                    st.info(
                        "No matching records were found in the "
                        "current synthetic demo corpus."
                    )

                else:
                    st.success(data["summary"])

                if data["recommended_information"]:
                    st.markdown("**Additional recommended information:**")
                    for item in data["recommended_information"]:
                        st.write(f"- {item}")

                matches = data["potential_matches"]


                if matches:
                    st.subheader("Potential scheme matches")

                    for match in matches:
                        with st.expander(
                                                    f'{match["scheme_name"]} — '
                                                    f'{match["assessment"]}',
                                                    expanded=True
                                                ):
                            # Record provenance
                            st.markdown("**Record provenance**")

                            record_label = match.get(
                                "record_label",
                                "Record provenance not available."
                            )
                            source = match.get("source", {})
                            source_type = source.get(
                                "source_type", "unknown"
                            )
                            verification_status = source.get(
                                "verification_status", "unverified"
                            )

                            if (
                                source_type == "synthetic_demo"
                                or source_type != "official"
                                or verification_status != "verified"
                            ):
                                st.warning(record_label)
                            else:
                                st.info(record_label)
                            st.write(
                                "Source name:",
                                source.get("name", "Not available")
                            )
                            st.write(
                                "Source URL:",
                                source.get("url") or "Not available"
                            )
                            st.write(
                                "Last checked:",
                                source.get("checked_on", "Not available")
                            )
                            st.write(
                                "Verification status:",
                                verification_status
                            )
                            st.write(
                                "Verification method:",
                                source.get(
                                    "verification_method",
                                    "not_verified"
                                )
                            )

                            evidence = source.get(
                                "verification_evidence"
                            )
                            st.write(
                                "Verification evidence:",
                                evidence or "No verification evidence recorded."
                            )

                            # Eligibility assessment
                            st.divider()
                            st.markdown("**Eligibility criteria checks**")
                            st.write(match["disclaimer"])

                            checks = match.get("checks", [])

                            if checks:
                                for check in checks:
                                    criterion = check.get(
                                        "criterion", "Criterion"
                                    )
                                    result = check.get("result")
                                    profile_value = check.get(
                                        "profile_value"
                                    )
                                    rule = check.get("rule", {})
                                    unit = check.get("unit", "")

                                    if result is True:
                                        status_label = "Passed"
                                    elif result is False:
                                        status_label = "Not met"
                                    else:
                                        status_label = "Unknown"

                                    st.markdown(
                                        f"**{criterion} — {status_label}**"
                                    )
                                    st.write(
                                        f"Your value: {profile_value} {unit}"
                                    )

                                    minimum = rule.get("minimum")
                                    maximum = rule.get("maximum")

                                    if (
                                        minimum is not None
                                        and maximum is not None
                                    ):
                                        st.caption(
                                            f"Configured range: "
                                            f"{minimum}–{maximum} {unit}"
                                        )
                                    elif minimum is not None:
                                        st.caption(
                                            f"Configured minimum: "
                                            f"{minimum} {unit}"
                                        )
                                    elif maximum is not None:
                                        st.caption(
                                            f"Configured maximum: "
                                            f"{maximum} {unit}"
                                        )
                            else:
                                st.info(
                                    "No criteria checks are available."
                                )

                            if match.get("unknown_criteria"):
                                st.write(
                                    "Unknown criteria:",
                                    match["unknown_criteria"]
                                )


                document_details = data.get("document_details", [])
                if document_details:
                    st.subheader("4. Preliminary document information")
                    st.warning(
                        "These entries are illustrative demo information. "
                        "They are not confirmed government document requirements. "
                        "Do not arrange or submit documents based only on this list."
                    )
                    for index, document in enumerate(document_details):
                        with st.container(border=True):
                            st.markdown(f"**{document['name']}**")
                            status = document.get(
                                "requirement_status", "unverified"
                            )
                            if status == "unverified":
                                st.warning("Status: Unverified")
                            elif status == "required":
                                st.success("Status: Required — verify the source")

                if data["next_steps"]:
                    st.subheader("Next steps")
                    for step in data["next_steps"]:
                        st.write(f"→ {step}")

                with st.expander("Agent workflow trace"):
                    for event in data["workflow_trace"]:
                        st.write(f"• {event}")

                st.error(data["safety_notice"])

        except ValueError as exc:
            st.error(f"Please check your input: {exc}")

        except requests.RequestException as exc:
            st.error(
                f"Cannot reach the API at {API_URL}. "
                f"Start FastAPI first. Details: {exc}"
            )

st.divider()

st.caption(
    "Privacy and safety: This prototype processes the submitted profile "
    "locally. It does not submit government applications or guarantee "
    "eligibility or approval."
)
