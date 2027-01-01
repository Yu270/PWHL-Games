import streamlit as st

st.set_page_config(page_title="LPHF",page_icon="🏠")

st.title("Ligue professionnelle de hockey féminin")

with st.container():
    st.subheader("Parties de la LPHF")
    st.markdown("Cette application comprend un explorateur de parties de la **Ligue professionnelle de hockey féminin** (LPHF). Elle comprend aussi un outil de prédiction de résultats.")
    st.text("")
    st.markdown("Source des données : API HockeyTech ([référence](https://github.com/IsabelleLefebvre97/PWHL-Data-Reference))")
    st.markdown("Récupération et traitement des données : repo [GitHub](https://github.com/Yu270/PWHL-Games/tree/main/data)")
