import { BASE_URL, eventStatus, chatMessages, getActiveDocumentId } from "./main.js"

const searchForm = document.querySelector("#search-form")
const searchInput = document.querySelector("#search-input")
const searchButton = document.querySelector("#search-button")
const searchIcon = document.querySelector("#search-icon")
const searchSpinner = document.querySelector("#search-spinner")
const searchButtonLabel = document.querySelector("#search-button-label")
const resultNavigation = document.querySelector("#search-result-navigation")
const previousResultButton = document.querySelector("#previous-search-result")
const nextResultButton = document.querySelector("#next-search-result")

let searchResultsList = []
let activeResultIndex = -1

document.addEventListener("chat:changed", () => {
    searchInput.value = ""
    searchResultsList = []
    activeResultIndex = -1
    resultNavigation.classList.add("hidden")
})



searchForm.addEventListener("submit", async (event)=>{
    event.preventDefault()

    const activeDocumentId = getActiveDocumentId()
    
    

    if (activeDocumentId === null) {
        eventStatus.classList.remove("hidden")
        eventStatus.textContent = "Upload or select a chat before searching."
        return
    }

    const query = searchInput.value.trim()
    if(!query){ return }

    setSearchLoading(true)
    try {
        await searchResults(activeDocumentId, query)
    } catch (error) {
        // The error is shown in the status message by searchResults.
    } finally {
        setSearchLoading(false)
    }
})

function setSearchLoading(isLoading) {
    searchButton.disabled = isLoading
    searchIcon.classList.toggle("hidden", isLoading)
    searchSpinner.classList.toggle("hidden", !isLoading)
    searchButtonLabel.textContent = isLoading ? "Searching..." : "Search"
    searchButton.setAttribute("aria-label", isLoading ? "Searching" : "Search")
}


async function searchResults(docID, query){
    try {
            const response = await fetch (`${BASE_URL}/search`, {
                method : "POST",
                headers : {"Content-Type" : "application/json"},
                body : JSON.stringify({
                    document_id : docID,
                    query : query
                })
            })

            const results = await response.json()
            if(!response.ok){
                throw new Error(results.detail || `HTTP Error ${response.status}`)
            }

            searchResultsList = Array.isArray(results) ? results : []
            activeResultIndex = searchResultsList.length ? 0 : -1
            resultNavigation.classList.toggle("hidden", searchResultsList.length === 0)

            if (!searchResultsList.length) {
                eventStatus.classList.remove("hidden")
                eventStatus.textContent = "No search results found."
                return
            }

            eventStatus.classList.add("hidden")
            showSearchResult(activeResultIndex)
        }

     catch (error) {

        eventStatus.textContent = `Error: ${error.message}`
        return
    }
   
}










function showSearchResult(index) {
    const result = searchResultsList[index]
    const targets = (result?.message_ids ?? [])
        .map(messageId => chatMessages.querySelector(`[data-message-id="${CSS.escape(String(messageId))}"]`))
        .filter(Boolean)
    const target = targets[0]
    if (!target) return false

    activeResultIndex = index
    target.scrollIntoView({ behavior: "instant", block: "center" })

    targets.forEach((bubble, messageIndex) => {
        bubble.animate([
            { boxShadow: "0 1px 3px rgba(0, 0, 0, 0.1)", filter: "brightness(1)" },
            { boxShadow: "0 0 0 2px rgba(22, 133, 107, 0.42), 0 2px 8px rgba(22, 133, 107, 0.12)", filter: "brightness(1.04)" },
            { boxShadow: "0 1px 3px rgba(0, 0, 0, 0.1)", filter: "brightness(1)" }
        ], {
            duration: 1550,
            delay: messageIndex * 45,
            easing: "ease-in-out"
        })
    })
    return true
}

function moveResult(direction) {
    if (!searchResultsList.length) return
    for (let offset = 1; offset <= searchResultsList.length; offset++) {
        const nextIndex = (activeResultIndex + direction * offset + searchResultsList.length) % searchResultsList.length
        if (showSearchResult(nextIndex)) return
    }
}

previousResultButton.addEventListener("click", () => moveResult(-1))
nextResultButton.addEventListener("click", () => moveResult(1))
