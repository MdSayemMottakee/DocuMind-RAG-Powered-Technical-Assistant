document.addEventListener('DOMContentLoaded', () => {
    // --- State ---
    let hasApiKey = false;
    let chatHistory = [];
    
    // --- DOM Elements ---
    const apiKeyInput = document.getElementById('api-key-input');
    const saveKeyBtn = document.getElementById('save-key-btn');
    const keyStatus = document.getElementById('key-status');
    
    const uploadArea = document.getElementById('upload-area');
    const fileInput = document.getElementById('file-input');
    const uploadStatus = document.getElementById('upload-status');
    
    const documentList = document.getElementById('document-list');
    const docCountBadge = document.getElementById('doc-count');
    
    const topKSlider = document.getElementById('top-k-slider');
    const topKValue = document.getElementById('top-k-value');
    
    const chatContainer = document.getElementById('chat-container');
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const sendBtn = document.getElementById('send-btn');
    const clearChatBtn = document.getElementById('clear-chat-btn');
    
    const mobileMenuBtn = document.getElementById('mobile-menu-btn');
    const sidebar = document.querySelector('.sidebar');
    const welcomeScreen = document.getElementById('welcome-screen');

    // --- API Interactions ---
    
    // 1. API Key
    saveKeyBtn.addEventListener('click', async () => {
        const key = apiKeyInput.value.trim();
        if (!key) return;
        
        saveKeyBtn.disabled = true;
        keyStatus.innerHTML = '<span style="color:var(--text-tertiary)">Saving...</span>';
        
        try {
            const formData = new FormData();
            formData.append('key', key);
            
            const res = await fetch('/api/key', {
                method: 'POST',
                body: formData
            });
            
            const data = await res.json();
            
            if (res.ok) {
                keyStatus.innerHTML = `<span class="status-success"><i class="fa-solid fa-check"></i> ${data.message}</span>`;
                hasApiKey = true;
                apiKeyInput.value = '';
                apiKeyInput.placeholder = 'API Key set (••••••••)';
                fetchDocuments();
            } else {
                throw new Error(data.detail || 'Failed to save key');
            }
        } catch (err) {
            keyStatus.innerHTML = `<span class="status-error"><i class="fa-solid fa-circle-exclamation"></i> ${err.message}</span>`;
        } finally {
            saveKeyBtn.disabled = false;
        }
    });

    // 2. Upload Documents
    const handleFiles = async (files) => {
        if (!hasApiKey) {
            uploadStatus.innerHTML = '<span class="status-error"><i class="fa-solid fa-circle-exclamation"></i> Set API Key first</span>';
            return;
        }
        
        if (files.length === 0) return;
        
        for (let file of files) {
            uploadStatus.innerHTML = `<span style="color:var(--text-tertiary)"><i class="fa-solid fa-spinner fa-spin"></i> Uploading ${file.name}...</span>`;
            
            try {
                const formData = new FormData();
                formData.append('file', file);
                
                const res = await fetch('/api/upload', {
                    method: 'POST',
                    body: formData
                });
                
                const data = await res.json();
                
                if (res.ok) {
                    uploadStatus.innerHTML = `<span class="status-success"><i class="fa-solid fa-check"></i> ${file.name} uploaded (${data.chunks} chunks)</span>`;
                } else {
                    throw new Error(data.detail || `Failed to upload ${file.name}`);
                }
            } catch (err) {
                uploadStatus.innerHTML = `<span class="status-error"><i class="fa-solid fa-circle-exclamation"></i> ${err.message}</span>`;
                break; // Stop on first error
            }
        }
        
        setTimeout(() => { uploadStatus.innerHTML = ''; }, 3000);
        fetchDocuments();
    };

    fileInput.addEventListener('change', (e) => handleFiles(e.target.files));
    
    uploadArea.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadArea.classList.add('dragover');
    });
    
    uploadArea.addEventListener('dragleave', () => {
        uploadArea.classList.remove('dragover');
    });
    
    uploadArea.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadArea.classList.remove('dragover');
        if (e.dataTransfer.files) {
            handleFiles(e.dataTransfer.files);
        }
    });

    // 3. Document List
    const fetchDocuments = async () => {
        if (!hasApiKey) return;
        try {
            const res = await fetch('/api/documents');
            const data = await res.json();
            
            const docs = data.documents;
            const docNames = Object.keys(docs);
            
            docCountBadge.textContent = docNames.length;
            
            if (docNames.length === 0) {
                documentList.innerHTML = '<div class="empty-docs">No documents uploaded yet</div>';
                return;
            }
            
            documentList.innerHTML = '';
            docNames.forEach(name => {
                const info = docs[name];
                
                const docItem = document.createElement('div');
                docItem.className = 'doc-item';
                docItem.innerHTML = `
                    <div class="doc-info">
                        <span class="doc-type">${info.type}</span>
                        <span class="doc-name" title="${name}">${name}</span>
                    </div>
                    <button class="delete-doc-btn" data-name="${name}" title="Remove Document">
                        <i class="fa-solid fa-xmark"></i>
                    </button>
                `;
                documentList.appendChild(docItem);
            });
            
            // Attach delete handlers
            document.querySelectorAll('.delete-doc-btn').forEach(btn => {
                btn.addEventListener('click', async (e) => {
                    const name = e.currentTarget.dataset.name;
                    await deleteDocument(name);
                });
            });
            
        } catch (err) {
            console.error('Error fetching documents', err);
        }
    };

    const deleteDocument = async (name) => {
        try {
            await fetch(`/api/documents/${encodeURIComponent(name)}`, { method: 'DELETE' });
            fetchDocuments();
        } catch (err) {
            console.error('Error deleting document', err);
        }
    };

    // 4. Chat interactions
    topKSlider.addEventListener('input', (e) => {
        topKValue.textContent = e.target.value;
    });

    chatInput.addEventListener('input', () => {
        sendBtn.disabled = chatInput.value.trim().length === 0;
        // Auto-resize textarea
        chatInput.style.height = 'auto';
        chatInput.style.height = (chatInput.scrollHeight) + 'px';
        if (chatInput.value.trim() === '') chatInput.style.height = 'auto';
    });

    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            if (!sendBtn.disabled) chatForm.dispatchEvent(new Event('submit'));
        }
    });

    const addMessage = (content, role, sources = null) => {
        if (welcomeScreen.style.display !== 'none') {
            welcomeScreen.style.display = 'none';
        }

        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${role}`;
        
        let avatarIcon = role === 'user' ? '<i class="fa-solid fa-user"></i>' : 'DM';
        
        let sourcesHtml = '';
        if (sources && sources.length > 0) {
            let pills = sources.map((src, idx) => {
                const scorePct = Math.round(src.score * 100);
                return `<div class="source-pill" title="${src.text.replace(/"/g, '&quot;')}">
                    <span class="score">${scorePct}%</span>
                    <span>${src.doc_name.substring(0, 15)}... (p.${src.page_num})</span>
                </div>`;
            }).join('');
            
            sourcesHtml = `
                <div class="sources-container">
                    <div class="sources-title"><i class="fa-solid fa-link"></i> Sources</div>
                    <div class="sources-list">${pills}</div>
                </div>
            `;
        }

        // Convert basic markdown to HTML for AI responses
        let formattedContent = content;
        if (role === 'ai') {
            formattedContent = content
                .replace(/\\n/g, '<br>')
                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                .replace(/\*(.*?)\*/g, '<em>$1</em>')
                .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
                .replace(/`(.*?)`/g, '<code>$1</code>');
        }

        msgDiv.innerHTML = `
            <div class="avatar">${avatarIcon}</div>
            <div class="bubble">
                <p>${formattedContent}</p>
                ${sourcesHtml}
            </div>
        `;
        
        chatContainer.appendChild(msgDiv);
        scrollToBottom();
    };

    const showLoading = () => {
        const loadDiv = document.createElement('div');
        loadDiv.className = 'message ai loading-msg';
        loadDiv.id = 'loading-indicator';
        loadDiv.innerHTML = `
            <div class="avatar">DM</div>
            <div class="bubble">
                <div class="loading-indicator">
                    <div class="dot"></div>
                    <div class="dot"></div>
                    <div class="dot"></div>
                </div>
            </div>
        `;
        chatContainer.appendChild(loadDiv);
        scrollToBottom();
    };

    const removeLoading = () => {
        const loadDiv = document.getElementById('loading-indicator');
        if (loadDiv) loadDiv.remove();
    };

    const scrollToBottom = () => {
        chatContainer.scrollTop = chatContainer.scrollHeight;
    };

    chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        
        const query = chatInput.value.trim();
        if (!query) return;
        
        if (!hasApiKey) {
            alert('Please set your Gemini API Key in the sidebar first.');
            return;
        }
        
        const docCount = parseInt(docCountBadge.textContent || '0');
        if (docCount === 0) {
            alert('Please upload at least one document first.');
            return;
        }
        
        // Add User Message
        addMessage(query, 'user');
        chatHistory.push({ role: 'user', content: query });
        
        // Reset Input
        chatInput.value = '';
        chatInput.style.height = 'auto';
        sendBtn.disabled = true;
        
        // Show Loading
        showLoading();
        
        try {
            const reqBody = {
                query: query,
                top_k: parseInt(topKSlider.value),
                chat_history: chatHistory.slice(-6) // Send last 6 messages
            };

            const res = await fetch('/api/query', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(reqBody)
            });
            
            const data = await res.json();
            
            removeLoading();
            
            if (res.ok) {
                addMessage(data.answer, 'ai', data.sources);
                chatHistory.push({ role: 'assistant', content: data.answer });
            } else {
                throw new Error(data.detail || 'Error generating response');
            }
        } catch (err) {
            removeLoading();
            addMessage(`Error: ${err.message}`, 'ai');
        }
    });

    clearChatBtn.addEventListener('click', () => {
        chatContainer.innerHTML = '';
        chatContainer.appendChild(welcomeScreen);
        welcomeScreen.style.display = 'block';
        chatHistory = [];
    });

    // Mobile menu toggle
    mobileMenuBtn.addEventListener('click', () => {
        sidebar.classList.toggle('open');
    });

    // Close sidebar on click outside on mobile
    document.addEventListener('click', (e) => {
        if (window.innerWidth <= 768 && sidebar.classList.contains('open') && 
            !sidebar.contains(e.target) && e.target !== mobileMenuBtn && !mobileMenuBtn.contains(e.target)) {
            sidebar.classList.remove('open');
        }
    });
});
