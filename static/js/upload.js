import { displayChat, getMessages, BASE_URL, eventStatus } from "./main.js";


const uploadForm = document.querySelector('#upload-form')
const uploadBtn = document.querySelector('#upload-btn')
const uploadedDocuments = document.querySelector('#uploaded-documents')


// JSON format plain text inside HTML tags
const documentIdList = document.querySelector("#document-id-list");

const docIds = JSON.parse(documentIdList.textContent).map(doc => doc.documents_id)  


async function uploadFile(event) {
        event.preventDefault()
    try {
        uploadBtn.disabled = true
        eventStatus.classList.remove("hidden")
        eventStatus.textContent = "Uploading please wait..."

        const formData = new FormData()
        const fileInput = document.querySelector('#file-input')

        if(!fileInput.files.length){
            eventStatus.textContent = 'Please select a file to upload'
            console.error("No File uploaded")

            return
        }

        formData.append("file", fileInput.files[0])     //file matches FastAPI parameter name

        const response = await fetch(`${BASE_URL}/upload`, {
            method : "POST",
            body : formData
        })
        uploadForm.reset()
        
        const data = await response.json()
        
        if(!response.ok){
            throw new Error(data.detail || `HTTP Error ${response.status}`);
        }

        // Upload success
        eventStatus.textContent = "Upload Successful"
        setTimeout(() => {
            eventStatus.textContent = ''
            eventStatus.classList.add("hidden")
            }, 6000);

        
        // if file upload is successful, the document id returned is pushed into the docIds Array(parsed from documentIdList)
        docIds.push(data.document_id)
        // console.log(docIds)

        documentsUploaded()
        
        // display uses the newly uploaded doc id and shows the messeges onscreen
        displayChat(data.document_id, data.chat)
        console.log(data)
        
        return data
    } catch (error) {
        eventStatus.textContent = error.message || "Oops. Something went wrong. Please try again."
        throw error
    }
    finally {
        uploadBtn.disabled = false
    }
}


uploadForm.addEventListener('submit', uploadFile)






// Shows the list if all of the documents that have been uploaded by the current session, runs when the page is loaded or an upload is made
async function documentsUploaded(){

    documentIdList.classList.add("hidden")  // hides the document id list returned from backend

    // cleared out to avoid appending on top of old data
    uploadedDocuments.replaceChildren()

    docIds.forEach(docID =>{
        const documentParagraph = document.createElement('p')
        documentParagraph.textContent = docID
        uploadedDocuments.append(documentParagraph)

        // each document returns the messages with that id
        documentParagraph.addEventListener('click', ()=>{
            getMessages(docID)
        })


})
}

documentsUploaded()
