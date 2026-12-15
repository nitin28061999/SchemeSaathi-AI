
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
    if not value:
        return None
    return int(value)


def optional_float(value):
    value = value.strip()
    if not value:
        return None
    return float(value)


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
                    st.subheader(
                        "Potential matches — synthetic demo records"
                    )

                    for match in matches:
                        with st.expander(
                            f'{match["scheme_name"]} — '
                            f'{match["assessment"]}',
                            expanded=True
                        ):
                            st.write(match["disclaimer"])
                            st.markdown("**Criteria checks**")
                            st.json(match["checks"])

                            if match["unknown_criteria"]:
                                st.write(
                                    "Unknown criteria:",
                                    match["unknown_criteria"]
                                )

                            st.write("Source:", match["source"])

                if data["document_checklist"]:
                    st.subheader("Preliminary document checklist")
                    for index, item in enumerate(
                        data["document_checklist"]
                    ):
                        st.checkbox(
                            item,
                            key=f'{data["case_id"]}-doc-{index}'
                        )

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
