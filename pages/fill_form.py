import random
from datetime import datetime

class FillForm:
    def __init__(self, page):
        self.page = page
        self.add_form_button = page.get_by_role("button", name="Add Data")
        self.entered_data = {}

    def click_add_form(self):
        self.add_form_button.click()

    def add_data(self):
        self.click_add_form()

        Entity_dropdown = self.page.get_by_placeholder("Select Entity")
        Entity_dropdown.wait_for(state='visible', timeout=15000)
        Entity_dropdown.click()
        
        # Wait for the backend to load the entity list
        self.page.wait_for_timeout(4000)
        
        # Filter out the "No results found" placeholder to ensure a real entity is selected
        valid_entities = self.page.locator(".cdk-overlay-container ul li").filter(has_not_text="No results found")
        valid_entities.first.wait_for(state='visible', timeout=10000)
        count = valid_entities.count()
        random_index = random.randint(0, count - 1)
        Entity = valid_entities.nth(random_index)  # Select a random entity from the list of valid options
        
        # Get the text before clicking, because clicking closes the dropdown
        # and removes the element from the DOM, causing a timeout if called after.
        entity_text = Entity.inner_text()
        Entity.click() 
        print(f"Selected Entity: {entity_text}")
        
        # Give some time to observe the selection
        self.page.wait_for_timeout(2000)
        
        # Enter today's date in the date picker
        today_date = datetime.today().strftime('%Y-%m-%d')
        date_input = self.page.locator("#cdk-accordion-child-0 > div > div > div:nth-child(2) > div.w-50 > app-date-picker > div > div > input")
        date_input.wait_for(state='visible', timeout=5000)
        
        # We use fill to type into the date field. If the UI format requires mm/dd/yyyy, we might need to adjust.
        # But 'YYYY-MM-DD' is the standard value format for <input type="date">.
        date_input.fill(today_date)
        print(f"Entered date: {today_date}")
        
        # Give some time to observe the date entry
        self.page.wait_for_timeout(2000)
        
        # Select Emission source randomly
        # Try multiple strategies to find the emission source input
        emission_source_input = None
        strategies = [
            # Strategy 1: by placeholder text
            lambda: self.page.get_by_placeholder("Select Emission Source"),
            # Strategy 2: the second app-combo-box input on the form (first is Entity)
            lambda: self.page.locator("app-combo-box input").nth(1),
            # Strategy 3: original CSS path
            lambda: self.page.locator("#cdk-accordion-child-0 > div > div > div:nth-child(3) > div.w-50 > app-combo-box > div > div > input"),
        ]
        for i, strategy in enumerate(strategies):
            try:
                candidate = strategy()
                candidate.wait_for(state='visible', timeout=3000)
                emission_source_input = candidate
                print(f"Found Emission Source input using strategy {i + 1}")
                break
            except Exception:
                continue
        
        if emission_source_input is None:
            print("Could not find Emission Source input with any strategy!")
            option_text = None
            count = 0
        else:
            emission_source_input.click()
            
            # Give some time to load the data from backend api
            self.page.wait_for_timeout(4000)
            
            # Wait for dropdown options — use role="option" which matches the Angular CDK listbox
            valid_options = self.page.locator(".cdk-overlay-container li[role='option']").filter(has_not_text="No results found")
            valid_options.first.wait_for(state='visible', timeout=5000)
            
            # Count the available options and select one randomly
            count = valid_options.count()
            if count > 0:
                random_index = random.randint(0, count - 1)
                option_to_click = valid_options.nth(random_index)
                # Scroll into view
                option_to_click.scroll_into_view_if_needed()
                
                # Get the text before clicking to avoid TargetClosedError
                option_text = option_to_click.inner_text()

                # Small wait before click
                self.page.wait_for_timeout(500)

                option_to_click.click()
                print(f"Selected Emission Source: {option_text}")
                
                # Give some time to observe the emission source selection
                self.page.wait_for_timeout(2000)
            else:
                option_text = None
                print("No emission source options found!")
        
        # Enter random 4 digit quantity
        random_quantity = str(random.randint(1000, 9999))
        quantity_input = self.page.locator("#cdk-accordion-child-0 > div > div > div:nth-child(7) > div.w-50 > app-input-field > div > div > input")
        quantity_input.wait_for(state='visible', timeout=5000)
        
        # Scroll the field into the center of the viewport so it's clearly visible
        quantity_input.evaluate("node => node.scrollIntoView({block: 'center'})")
        
        quantity_input.fill(random_quantity)
        print(f"Entered Quantity: {random_quantity}")
        
        # Give some time to observe the quantity entry
        self.page.wait_for_timeout(2000)
        
        save_button = self.page.get_by_role("button", name="Save Entry")
        save_button.wait_for(state='visible', timeout=10000)
        if not save_button.is_visible():
            save_button.scroll_into_view_if_needed()
        self._click_save_button(save_button)
        self._confirm_duplicate_save_if_needed()
        print("Clicked Save entry button")

        self.page.wait_for_timeout(10000)

        data = {
            "entity_text": entity_text,
            "today_date": today_date,
            "option_text": option_text,
            "random_quantity": random_quantity,
            "count": count,
        }
        self.entered_data = data
        return data

    def _click_save_button(self, button):
        try:
            button.click(timeout=5000)
        except Exception:
            button.click(force=True, timeout=5000)

    def _confirm_duplicate_save_if_needed(self):
        duplicate_save_button = self.page.locator(
            "xpath=//mat-dialog-container//app-generic-dialog//button[normalize-space(.)='Save']"
        )
        try:
            duplicate_save_button.first.wait_for(state='visible', timeout=5000)
            duplicate_save_button.first.scroll_into_view_if_needed()
            duplicate_save_button.first.click(timeout=5000)
            print("Duplicate entry dialog detected and confirmed by clicking Save.")
            self.page.wait_for_timeout(1000)
        except Exception:
            # No duplicate confirmation dialog appeared.
            return
