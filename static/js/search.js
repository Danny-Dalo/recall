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
const resultPosition = document.querySelector("#search-result-position")

let searchResultsList = []
let activeResultIndex = -1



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
                resultPosition.textContent = "0 / 0"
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
    const messageId = result?.message_ids?.[0]
    if (messageId === undefined || messageId === null) return

    const target = chatMessages.querySelector(`[data-message-id="${CSS.escape(String(messageId))}"]`)
    if (!target) {
        eventStatus.classList.remove("hidden")
        eventStatus.textContent = "Could not find that message in the currently displayed chat."
        return
    }

    activeResultIndex = index
    resultPosition.textContent = `${index + 1} / ${searchResultsList.length}`
    target.scrollIntoView({ behavior: "instant", block: "center" })
    target.classList.add("ring-2", "ring-[#16856b]", "ring-offset-2")
    window.setTimeout(() => target.classList.remove("ring-2", "ring-[#16856b]", "ring-offset-2"), 1400)
}

function moveResult(direction) {
    if (!searchResultsList.length) return
    const nextIndex = (activeResultIndex + direction + searchResultsList.length) % searchResultsList.length
    showSearchResult(nextIndex)
}

previousResultButton.addEventListener("click", () => moveResult(-1))
nextResultButton.addEventListener("click", () => moveResult(1))
