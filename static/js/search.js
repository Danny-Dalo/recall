import { BASE_URL, eventStatus, getActiveDocumentId, jumpToResult } from "./main.js"

const searchForm = document.querySelector("#search-form")
const searchInput = document.querySelector("#search-input")
const searchButton = document.querySelector("#search-button")
const searchIcon = document.querySelector("#search-icon")
const searchSpinner = document.querySelector("#search-spinner")
const searchButtonLabel = document.querySelector("#search-button-label")
const panel = document.querySelector('#search-results'), list = document.querySelector('#result-list')
const position = document.querySelector('#result-position')
let matches = [], current = 0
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

            matches = Array.isArray(results) ? results : (results.results || [])
            current = 0
            renderMatches()
            eventStatus.textContent = matches.length ? "" : "No relevant messages found."
            eventStatus.classList.toggle("hidden", matches.length > 0)
        }

     catch (error) {

        eventStatus.textContent = `Error: ${error.message}`
        return
    }
   
}

function renderMatches() {
    list.replaceChildren()
    panel.classList.toggle('hidden', matches.length === 0)
    if (!matches.length) { position.textContent = 'No matching chunks found'; return }

    selectMatch()
}


function selectMatch() {
    if (!matches.length) return

    position.textContent = `Match ${current + 1} of ${matches.length}`
    list.querySelectorAll('button').forEach((button, i) => button.classList.toggle('ring-2', i === current))
    jumpToResult(matches[current].message_ids || [])
}
document.querySelector('#result-prev').addEventListener('click', () => 
    { current = (current - 1 + matches.length) % matches.length; selectMatch() })
document.querySelector('#result-next').addEventListener('click', () => { current = (current + 1) % matches.length; selectMatch() })










