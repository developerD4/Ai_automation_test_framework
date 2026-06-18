class LogoutPage:
    def __init__(self, page):
        self.page = page
        
        # Profile menu which likely needs to be clicked first to reveal the logout button
        self.profile_menu = page.locator("div.user-actions.relative.inline-flex.mr-1.ml-2")
        
        # The specific logout button selector provided by the user
        self.logout_button = page.locator("xpath=/html/body/app-root/app-esg-app/app-body/div/app-header/div[2]/div/div[3]/div/div/div[2]/app-header-action-popup/div/div[3]/button")
        
        # The logout confirmation button selector
        self.logout_confirm_button = page.locator("xpath=//*[@id='mat-mdc-dialog-0']/div/div/app-delete-confirm-dialog/div/div[3]/div/app-button[2]/button")

    def logout(self):
        print("Initiating logout process...")
        
        # If the logout button is not visible, try clicking the profile menu first
        try:
            self.profile_menu.wait_for(state='visible', timeout=10000)
            self.profile_menu.click()
            print("Clicked profile menu.")
        except Exception as e:
            print(f"Could not click profile menu: {e}")
            
        # Wait for the logout button to become visible and click it
        self.logout_button.wait_for(state='visible', timeout=10000)
        self.logout_button.click()
        print("Clicked logout button.")
        
        print("Waiting for logout confirmation dialog...")
        self.logout_confirm_button.wait_for(state='visible', timeout=5000)
        self.logout_confirm_button.click()
        print("Clicked logout confirmation button.")
        
        # Wait for the page to navigate back to the login screen
        self.page.wait_for_load_state("networkidle")
