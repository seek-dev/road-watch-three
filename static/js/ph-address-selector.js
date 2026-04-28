const API_BASE = "https://psgc.gitlab.io/api";

var my_handlers = {
    fill_provinces: function() {
        var region_code = $(this).val();
        var region_name = $(this).find("option:selected").text();
        $('#region-text').val(region_name);
        
        // Reset dependent dropdowns
        $('#province, #city, #barangay').empty().append('<option disabled selected>--</option>');
        $('#province-container').show(); 

        $.getJSON(`${API_BASE}/regions/${region_code}/provinces.json`, function(data) {
            var dropdown = $('#province');
            if (data && data.length > 0) {
                dropdown.empty().append('<option selected disabled>Choose Province</option>');
                data.sort((a, b) => a.name.localeCompare(b.name));
                $.each(data, function(key, entry) {
                    dropdown.append($('<option></option>').attr('value', entry.name).text(entry.name));
                });
            } else {
                // Handle regions with no provinces (like NCR)
                $('#province-container').hide();
                $('#province-text').val("N/A");
                my_handlers.fill_cities_by_region(region_code);
            }
        });
    },

    fill_cities_by_region: function(region_code) {
        var dropdown = $('#city');
        dropdown.empty().append('<option disabled selected>Loading Cities...</option>');
        $.getJSON(`${API_BASE}/regions/${region_code}/cities-municipalities.json`, function(data) {
            dropdown.empty().append('<option selected disabled>Choose City/Municipality</option>');
            data.sort((a, b) => a.name.localeCompare(b.name));
            $.each(data, function(key, entry) {
                dropdown.append($('<option></option>').attr('value', entry.name).text(entry.name));
            });
        });
    },

    fill_cities: function() {
        var province_code = $(this).val();
        if (!province_code) return;

        $('#province-text').val($(this).find("option:selected").text());
        var dropdown = $('#city');
        dropdown.empty().append('<option disabled selected>Loading Cities...</option>');
        
        $.getJSON(`${API_BASE}/provinces/${province_code}/cities-municipalities.json`, function(data) {
            dropdown.empty().append('<option selected disabled>Choose City/Municipality</option>');
            data.sort((a, b) => a.name.localeCompare(b.name));
            $.each(data, function(key, entry) {
                dropdown.append($('<option></option>').attr('value', entry.name).text(entry.name));
            });
        });
    },

    fill_barangays: function() {
        var city_code = $(this).val();
        $('#city-text').val($(this).find("option:selected").text());
        var dropdown = $('#barangay');
        dropdown.empty().append('<option disabled selected>Loading Barangays...</option>');

        $.getJSON(`${API_BASE}/cities-municipalities/${city_code}/barangays.json`, function(data) {
            dropdown.empty().append('<option selected disabled>Choose Barangay</option>');
            data.sort((a, b) => a.name.localeCompare(b.name));
            $.each(data, function(key, entry) {
                dropdown.append($('<option></option>').attr('value', entry.name).text(entry.name));
            });
        });
    },

    onchange_barangay: function() {
        $('#barangay-text').val($(this).find("option:selected").text());
    }
};

$(document).ready(function() {
    // Event Listeners
    $('#region').on('change', my_handlers.fill_provinces);
    $('#province').on('change', my_handlers.fill_cities);
    $('#city').on('change', my_handlers.fill_barangays);
    $('#barangay').on('change', my_handlers.onchange_barangay);

    // Initial Load of Regions
    $.getJSON(`${API_BASE}/regions.json`, function(data) {
        var dropdown = $('#region');
        dropdown.empty().append('<option selected disabled>Choose Region</option>');
        data.sort((a, b) => a.name.localeCompare(b.name));
        $.each(data, function(key, entry) {
            dropdown.append($('<option></option>').attr('value', entry.code).text(entry.name));
        });
    });
});