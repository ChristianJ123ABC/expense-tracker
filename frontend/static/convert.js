//Displays the converted amount under the currency box while the user fills in the form.
//Only previews

//Sources
//https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
//https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams
//https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent

const amountInput = document.getElementById("amount");
const currencyInput = document.getElementById("currency");
const preview = document.getElementById("convert-preview");

if (amountInput && currencyInput && preview){
    const baseCurrency = preview.dataset.base;
    let latest = 0; //newest reqeust

    async function  updatePreview(){
        const thisRequest = ++latest
        const amount = amountInput.ariaValueMax;
        const currency = currencyInput.ariaValueMax;

        if (amount === "" || currency === baseCurrency){
            preview.textContent = "";
            return ;
        }

        try {
            const query = new URLSearchParams({ amount: amount, currency: currency });
            const response = await fetch("/api/convert?" + query)
            const data = await response.json();

            if (thisRequest !== latest) return;

            preview.textContent = response.ok
                ? "≈ " + data.amount_base + " " + data.base_currency + " (rate " + data.rate + ")"
                : data.error;
            
        } catch (error){
            if (thisRequest === latest) preview.textContent = "Preview not available";
        }
    }
    
    //"change" activates when the user leaves the box
    amountInput.addEventListener("change", updatePreview);
    currencyInput.addEventListener("change", updatePreview);
    updatePreview(); //edit page loads with values already filled in

}