let allBarangays = []; 

document.addEventListener('DOMContentLoaded', function() {
    loadBarangayCards();

    const searchInput = document.getElementById('brgySearch');
    const filterDropdown = document.getElementById('districtFilter');

    if (searchInput) searchInput.addEventListener('input', applyFilters);
    if (filterDropdown) filterDropdown.addEventListener('change', applyFilters);
});

async function loadBarangayCards() {
    try {
        const response = await fetch('/get_barangay_directory');
        allBarangays = await response.json(); 
        renderCards(allBarangays);
    } catch (error) {
        console.error("Error loading cards:", error);
    }
}

function renderCards(barangayList) {
    const container = document.getElementById('barangay-container');
    
    if (barangayList.length === 0) {
        container.innerHTML = "<p class='w-100 text-center'>No barangays found matching your criteria.</p>";
        return;
    }

    // Added onclick="handleBrgyClick('${brgy.barangay}')" to the div
    container.innerHTML = barangayList.map(brgy => `
        <div class="brgy-card" onclick="handleBrgyClick('${brgy.barangay}')" style="cursor: pointer;">
            <div class="district-badge">${brgy.district}</div>
            <div class="logo-container">
                <img src="/proxy-image?url=${encodeURIComponent(brgy.photo_path)}" 
                     alt="${brgy.barangay}" 
                     style="width: 100px; height: 100px; object-fit: contain;"
                     onerror="this.src='/static/assets/warning-icon.png'">
            </div>
            <h3>${brgy.barangay}</h3>
        </div>
    `).join('');
}

// Function to handle the alert
let selectedBrgy = ""; // To store which brgy was clicked

function handleBrgyClick(brgyName) {
    selectedBrgy = brgyName;
    
    // Update the text inside the modal
    document.querySelector('#modalBrgyText strong').innerText = brgyName;
    
    // Clear the email input in case it was used before
    document.getElementById('targetEmail').value = "";
    
    // Open the Bootstrap Modal
    $('#createAccountModal').modal('show');
}

async function submitAccountCreation() {
    const email = document.getElementById('targetEmail').value;
    
    if (!email || !email.includes('@')) {
        alert("Please enter a valid email address.");
        return;
    }

    // Show a "Processing" state on the button
    const btn = event.target;
    btn.disabled = true;
    btn.innerText = "Processing...";

    try {
        const response = await fetch('/create_barangay_account', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ 
                barangay_name: selectedBrgy,
                email: email 
            })
        });

        const result = await response.json();

        if (response.ok) {
            $('#createAccountModal').modal('hide');
        } else {
            alert("Error: " + result.message);
        }
    } catch (error) {
        console.error("Error:", error);
        alert("Server error. Please try again.");
    } finally {
        btn.disabled = false;
        btn.innerText = "Create & Send";
    }
}

function applyFilters() {
    const searchTerm = document.getElementById('brgySearch').value.toLowerCase();
    const selectedDistrict = document.getElementById('districtFilter').value;

    const filteredResults = allBarangays.filter(brgy => {
        const matchesSearch = brgy.barangay.toLowerCase().includes(searchTerm);
        const matchesDistrict = selectedDistrict === 'all' || brgy.district === selectedDistrict;
        
        return matchesSearch && matchesDistrict;
    });

    renderCards(filteredResults);
}